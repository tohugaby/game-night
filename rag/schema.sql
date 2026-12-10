-- Base de jeux pour la recherche mixte : filtres stricts SQL puis similarité sémantique.
-- Une ligne = un jeu = un seul chunk (pas de découpage de description).
-- Dimensions : 1536 (text-embedding-3-small par défaut), type vector (4 octets/dim, ~6 Ko par jeu).
-- Taille : ~200 Mo de vecteurs pour les 31 918 jeux classés ; la base complète (183 744 jeux, ~1,1 Go) dépasse la formule gratuite.
--
-- Le fichier peut être relancé sans risque : chaque ordre vérifie d'abord ce qui existe déjà
-- (« if not exists », « on conflict », « drop ... if exists »), comme un script Python idempotent.

-- ---------------------------------------------------------------------------
-- 1. Extensions (équivalent d'un « pip install » dans la base)
-- ---------------------------------------------------------------------------
create extension if not exists vector;    -- pgvector : type vector(n) et opérateur de distance <=>
create extension if not exists pg_trgm;   -- recherche floue sur les noms (jeux cités par les joueurs) : opérateur %, fonction similarity()

-- ---------------------------------------------------------------------------
-- 2. Table games : une ligne par jeu (comme un modèle Django, mais écrit à la main)
-- ---------------------------------------------------------------------------
create table if not exists games (                 -- ne fait rien si la table existe déjà
  bgg_id               integer primary key,          -- identifiant BGG, clé d'upsert (unique et non null)
  name                 text not null,                -- nom principal (souvent anglais) ; text = str sans longueur max
  alternate_names      text[] not null default '{}', -- text[] = liste de textes (list[str]) ; '{}' = liste vide
  year_published       smallint,                     -- smallint = entier sur 2 octets (-32 768 à 32 767)
  -- filtres stricts
  min_players          smallint,                     -- nombre de joueurs indiqué sur la boîte
  max_players          smallint,
  best_players         smallint[] not null default '{}', -- nombres de joueurs « idéaux » d'après le vote BGG
  recommended_players  smallint[] not null default '{}', -- nombres de joueurs « recommandés » d'après le vote BGG
  min_duration_min     integer,                      -- integer : certains wargames dépassent 32 767 min
  max_duration_min     integer,                      -- durée max d'une partie, en minutes
  min_age              smallint,                     -- âge minimum (boîte, sinon vote BGG) ; null = inconnu
  language_dependence  smallint,                     -- 1 (aucun texte) à 5 (injouable hors langue)
  bgg_weight           real,                         -- complexité BGG de 1 à 5 ; real = float sur 4 octets
  complexity           text check (complexity in ('easy','medium','hard')),       -- check = validation refusée si la valeur n'est pas dans la liste (comme choices=)
  mode                 text check (mode in ('competitive','cooperative','mixed')),
  solo                 boolean not null default false, -- jouable seul
  deck_building        boolean not null default false, -- mécanique de construction de deck
  types                text[] not null default '{}',   -- ex. {strategy,family}
  luck                 text check (luck in ('low','medium','high')),
  ai_review_fields     text[] not null default '{}',     -- champs à faire classer par l'IA (vidé une fois fait)
  themes               text[] not null default '{}',   -- ex. {fantasy,adventure}
  -- tri / affichage
  bgg_rating           real,                         -- note moyenne BGG
  bgg_bayes_rating     real,                         -- note « bayésienne » (corrigée du nombre de votes)
  bgg_rank             integer,                      -- rang BGG (null si non classé)
  users_rated          integer,                      -- nombre de votes
  categories           text[] not null default '{}', -- catégories BGG brutes
  mechanics            text[] not null default '{}', -- mécaniques BGG brutes
  description          text,
  thumbnail            text,                         -- URL de la miniature
  -- sémantique
  embedding            vector(1536),                 -- vecteur de 1536 nombres (type pgvector)
  embedding_model      text default 'text-embedding-3-small@1536', -- modèle qui a produit le vecteur
  fetched_at           timestamptz,                  -- timestamptz = datetime avec fuseau horaire
  updated_at           timestamptz not null default now() -- now() = date et heure de l'insertion
);

-- Sécurité : sans RLS, la table serait lisible et modifiable par l'API publique (clé anon).
-- Avec RLS et sans policy, seuls le rôle postgres (connexion directe, nœud Postgres n8n)
-- et la clé service_role y ont accès.
alter table games enable row level security;     -- RLS = Row Level Security : chaque ligne est filtrée par des règles (policies)

-- Index des filtres (pas d'index vectoriel : voir la note en bas).
-- Un index = un « dictionnaire » que Postgres tient à jour pour retrouver vite des lignes.
create index if not exists games_players_idx  on games using gin (recommended_players);  -- gin : index pour les listes (« ce nombre est-il dans la liste ? »)
create index if not exists games_duration_idx on games (max_duration_min);               -- index classique (B-tree) : comparaisons <, <=, =
create index if not exists games_age_idx      on games (min_age);
create index if not exists games_filters_idx  on games (complexity, mode);               -- index sur deux colonnes à la fois
create index if not exists games_themes_idx   on games using gin (themes);
create index if not exists games_name_trgm    on games using gin (name gin_trgm_ops);    -- index pg_trgm : accélère la recherche floue sur le nom

-- ---------------------------------------------------------------------------
-- 3. Vocabulaire partagé (valeurs en anglais, libellés français) : source unique pour le formulaire,
-- les profils joueurs et les fiches de jeux. Le site et n8n lisent cette table.
-- Placé AVANT search_games, dont le corps lit cette table.
-- ---------------------------------------------------------------------------
create table if not exists vocabulary (  -- champs = clés des colonnes games / JSON
  field       text not null,          -- complexity | luck | mode | types | themes | experience (profil joueur)
  value       text not null,          -- valeur stockée / échangée (anglais)
  label_fr    text not null,          -- libellé affiché
  sort_order  smallint not null default 0,   -- ordre d'affichage, et ordre des niveaux (low < medium < high)
  primary key (field, value)          -- clé primaire sur deux colonnes : le couple (field, value) est unique
);
alter table vocabulary enable row level security;                          -- RLS activé, comme pour games
drop policy if exists "vocabulary lisible par tous" on vocabulary;         -- supprime l'ancienne règle pour pouvoir la recréer
create policy "vocabulary lisible par tous" on vocabulary for select using (true);  -- lecture seule via l'API : toute ligne (true) est lisible, rien n'est modifiable

delete from vocabulary where field in ('type', 'theme');  -- 1re version au singulier, remplacée par types / themes
-- Insère (ou met à jour) toutes les valeurs ; chaque parenthèse = une ligne (field, value, label_fr, sort_order).
insert into vocabulary (field, value, label_fr, sort_order) values
  ('complexity', 'easy', 'Facile', 1), ('complexity', 'medium', 'Moyen', 2), ('complexity', 'hard', 'Difficile', 3),
  ('luck', 'low', 'Peu de hasard', 1), ('luck', 'medium', 'Hasard modéré', 2), ('luck', 'high', 'Beaucoup de hasard', 3),
  ('mode', 'competitive', 'Compétitif', 1), ('mode', 'cooperative', 'Coopératif', 2), ('mode', 'mixed', 'Mixte (équipes, traître)', 3),
  ('types', 'strategy', 'Stratégie', 1), ('types', 'thematic', 'Thématique', 2), ('types', 'family', 'Familial', 3),
  ('types', 'party', 'Ambiance', 4), ('types', 'abstract', 'Abstrait', 5), ('types', 'wargame', 'Wargame', 6),
  ('types', 'children', 'Enfants', 7), ('types', 'customizable_card_game', 'Jeu de cartes à collectionner', 8),
  ('experience', 'beginner', 'Débutant', 1), ('experience', 'casual', 'Occasionnel', 2), ('experience', 'expert', 'Confirmé', 3),
  ('themes', 'fantasy', 'Fantasy', 1), ('themes', 'adventure', 'Aventure', 2), ('themes', 'science_fiction', 'Science-fiction', 3),
  ('themes', 'horror', 'Horreur', 4), ('themes', 'economy', 'Économie', 5), ('themes', 'war', 'Guerre', 6),
  ('themes', 'historical', 'Historique', 7), ('themes', 'civilization', 'Civilisation', 8), ('themes', 'nature', 'Nature et animaux', 9),
  ('themes', 'mystery', 'Enquête', 10), ('themes', 'humor', 'Humour', 11), ('themes', 'party', 'Ambiance', 12)
-- « on conflict » : si le couple (field, value) existe déjà, on met à jour au lieu de planter
-- (comme update_or_create en Django). « excluded » = la ligne qu'on essayait d'insérer.
on conflict (field, value) do update set label_fr = excluded.label_fr, sort_order = excluded.sort_order;

-- ---------------------------------------------------------------------------
-- 4. Recherche mixte appelée depuis n8n (nœud Postgres, ou RPC Supabase /rest/v1/rpc/search_games).
-- Tous les filtres sont optionnels : null = pas de filtre.
-- Une fonction SQL = une def Python stockée dans la base ; les paramètres ont des valeurs par défaut
-- et peuvent être passés par nom avec « => » (comme des kwargs).
-- ---------------------------------------------------------------------------
drop function if exists search_games;  -- évite les doublons si la signature change
create or replace function search_games(
  query_embedding  vector(1536),             -- vecteur des envies du groupe (obligatoire : pas de default)
  p_players        int     default null,     -- nombre de joueurs présents
  p_max_duration   int     default null,     -- durée max d'une partie, en minutes
  p_complexities   text[]  default null,   -- ex. '{easy,medium}'
  p_modes          text[]  default null,   -- ex. '{cooperative,mixed}'
  p_max_luck       text    default null,   -- 'low' | 'medium' | 'high'
  p_min_age        int     default null,   -- âge du plus jeune joueur (filtre strict, décision du 8 déc.)
  p_max_language   int     default null,   -- ex. 2 si des joueurs ne lisent pas l'anglais
  p_exclude_ids    int[]   default '{}',     -- bgg_id des jeux à ne pas proposer
  p_themes         text[]  default '{}',   -- thèmes : bonus de tri, jamais filtre
  p_theme_boost    float   default 0.05,   -- bonus par thème commun, à régler sur de vraies requêtes
  p_limit          int     default 30        -- nombre max de jeux renvoyés
)
returns table (                              -- la fonction renvoie un tableau de lignes (comme une liste de dicts)
  bgg_id int, name text, min_players smallint, max_players smallint,
  min_duration_min int, max_duration_min int, complexity text, mode text,
  luck text, themes text[], bgg_rating real, similarity float, theme_matches int
)
language sql stable as $$                    -- corps en SQL pur ; stable = ne modifie rien ; le corps est entre deux « dollar-dollar » (comme des triples guillemets)
  -- Requête extérieure : trie et limite les jeux déjà filtrés par la sous-requête « ranked ».
  select * from (
    -- Sous-requête : colonnes à renvoyer + deux colonnes calculées (similarity, theme_matches).
    select game.bgg_id, game.name, game.min_players, game.max_players,
           game.min_duration_min, game.max_duration_min, game.complexity, game.mode,
           game.luck, game.themes, game.bgg_rating,
           -- <=> = distance cosinus de pgvector (0 = même sens, 2 = sens opposé) ; 1 - distance = similarité.
           -- ::vector(1536) convertit le paramètre au type attendu (:: = conversion de type, comme int("3")).
           1 - (game.embedding <=> query_embedding::vector(1536)) as similarity,
           -- Thèmes communs au jeu et au groupe : unnest déplie une liste en lignes, intersect garde
           -- les éléments communs (comme set(a) & set(b)), array() refait une liste, cardinality() = len().
           cardinality(array(select unnest(game.themes) intersect select unnest(p_themes))) as theme_matches
    from games as game                       -- « game » = nom court de la table dans cette requête (comme « for game in games »)
    where game.embedding is not null         -- jeu sans vecteur = impossible à comparer
      -- Nombre de joueurs : pas de filtre, ou nombre recommandé par le vote BGG (= any : « in » Python),
      -- ou, si personne n'a voté (liste vide), nombre compris entre le min et le max de la boîte.
      and (p_players is null
           or p_players = any(game.recommended_players)
           or (cardinality(game.recommended_players) = 0 and p_players between game.min_players and game.max_players))
      and (p_max_duration is null or game.max_duration_min <= p_max_duration)   -- durée max respectée
      and (p_complexities is null or game.complexity = any(p_complexities))     -- complexité dans la liste acceptée
      and (p_modes is null or game.mode = any(p_modes))                         -- mode dans la liste acceptée
      -- ordre des niveaux lu dans vocabulary.sort_order (source unique, décision Tom 9 déc.)
      -- Chaque (select ...) entre parenthèses renvoie un seul nombre : le rang du niveau de hasard
      -- du jeu, puis celui du plafond demandé ; le jeu passe si son rang est inférieur ou égal.
      and (p_max_luck is null
           or (select vocab.sort_order from vocabulary as vocab where vocab.field = 'luck' and vocab.value = game.luck)
              <= (select vocab.sort_order from vocabulary as vocab where vocab.field = 'luck' and vocab.value = p_max_luck))
      and (p_min_age is null or game.min_age <= p_min_age)   -- strict : âge inconnu = exclu
      -- Dépendance à la langue : un jeu sans info (null) est gardé, sinon il doit être sous le plafond.
      and (p_max_language is null or game.language_dependence is null or game.language_dependence <= p_max_language)
      and not (game.bgg_id = any(p_exclude_ids))             -- jeux exclus (déjà joués, refusés...)
  ) as ranked                                -- une sous-requête dans un from doit avoir un nom
  -- Tri : similarité + bonus par thème commun, du plus haut au plus bas ; à égalité, meilleure note BGG
  -- (nulls last = les jeux sans note en dernier).
  order by ranked.similarity + p_theme_boost * ranked.theme_matches desc, ranked.bgg_rating desc nulls last
  limit p_limit;                             -- garde les p_limit premiers (comme liste[:p_limit])
$$;

-- ---------------------------------------------------------------------------
-- 5. Jeux cités par les joueurs (« rejouer à Cthulhu ») et autocomplétion du formulaire :
-- recherche floue sur le nom et les titres alternatifs (titres français compris).
-- SECURITY DEFINER : le rôle site_reader peut l'appeler sans lire la table games.
-- ---------------------------------------------------------------------------
drop function if exists find_games_by_name(text, int);       -- (text, int) = signature exacte de la fonction à supprimer
create function find_games_by_name(p_name text, p_limit int default 8)
returns table (bgg_id int, name text, year_published smallint, score real)
-- security definer : la fonction s'exécute avec les droits de son créateur (postgres), pas de l'appelant.
-- set search_path : fixe où chercher les tables et fonctions (public, puis extensions où vit pg_trgm sur Supabase).
language sql stable security definer set search_path = public, extensions as $$
  select game.bgg_id, game.name, game.year_published,
         -- Score = meilleure ressemblance (0 à 1) entre le texte tapé et le nom principal
         -- ou l'un des titres alternatifs. coalesce(x, 0) remplace null par 0 (comme « x or 0 »).
         greatest(similarity(game.name, p_name),
                  coalesce((select max(similarity(alt_name, p_name)) from unnest(game.alternate_names) as alt_name), 0)) as score
  from games as game
  where length(trim(p_name)) >= 2            -- au moins 2 caractères tapés (trim = strip())
    -- % = « ressemble à » (pg_trgm) ; ilike = like sans tenir compte des majuscules ;
    -- '%' || p_name || '%' = « contient p_name » (|| concatène des textes, comme + en Python).
    and (game.name % p_name or game.name ilike '%' || p_name || '%'
         -- exists (...) = vrai si la sous-requête trouve au moins une ligne (comme any(...) en Python)
         or exists (select 1 from unnest(game.alternate_names) as alt_name where alt_name ilike '%' || p_name || '%'))
  -- Tri : d'abord les noms qui COMMENCENT par le texte tapé (true avant false avec desc),
  -- puis le meilleur score, puis les jeux les plus votés (les plus connus).
  order by (game.name ilike p_name || '%') desc, score desc, game.users_rated desc nulls last
  limit least(p_limit, 50);                  -- least = min() : jamais plus de 50 résultats
$$;
-- Retire le droit d'exécution par défaut (public = tout le monde, anon et authenticated = API Supabase).
-- Seuls les rôles à qui on le redonne (site_reader, voir create_site_reader.sql) pourront l'appeler.
revoke execute on function find_games_by_name(text, int) from public, anon, authenticated;

-- NOTE index vectoriel : les filtres stricts ramènent quelques centaines à quelques milliers de jeux ;
-- un calcul de distance exact sur ce sous-ensemble prend quelques millisecondes et ne perd aucun résultat.
-- Un index HNSW filtre APRÈS la recherche approximative (résultats manquants) et double la place prise.
-- À ajouter seulement si une recherche sans filtre devient lente :
-- create index on games using hnsw (embedding vector_cosine_ops);


-- ---------------------------------------------------------------------------
-- 6. Contrôle : valeurs présentes dans games mais absentes du vocabulaire (doit renvoyer 0 ligne).
-- Une vue = une requête enregistrée sous un nom, qu'on lit comme une table : select * from vocabulary_check;
-- security_invoker : la vue s'exécute avec les droits de celui qui la lit (respecte le RLS).
-- ---------------------------------------------------------------------------
create or replace view vocabulary_check with (security_invoker = true) as
  -- Partie 1 : thèmes. « games, unnest(themes) as theme » = une ligne par couple (jeu, thème),
  -- comme une double boucle « for game in games: for theme in game.themes ».
  select 'themes' as field, theme as value, count(*) as games from games, unnest(themes) as theme
   -- not exists : garde le thème seulement s'il n'a aucune ligne correspondante dans vocabulary
   where not exists (select 1 from vocabulary as vocab where vocab.field = 'themes' and vocab.value = theme)
   group by theme                            -- une ligne par thème inconnu, avec le nombre de jeux concernés
  union all                                  -- colle les résultats des deux parties l'un sous l'autre
  -- Partie 2 : même contrôle pour les types (les noms de colonnes viennent de la partie 1).
  select 'types', type_value, count(*) from games, unnest(types) as type_value
   where not exists (select 1 from vocabulary as vocab where vocab.field = 'types' and vocab.value = type_value)
   group by type_value;
