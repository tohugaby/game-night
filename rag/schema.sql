-- Base de jeux pour la recherche mixte : filtres stricts SQL puis similarité sémantique.
-- Une ligne = un jeu = un seul chunk (pas de découpage de description).
-- Dimensions : 1536 (text-embedding-3-small par défaut), type vector (4 octets/dim, ~6 Ko par jeu).
-- Taille : ~200 Mo de vecteurs pour les 31 918 jeux classés ; la base complète (183 744 jeux, ~1,1 Go) dépasse la formule gratuite.

create extension if not exists vector;
create extension if not exists pg_trgm;   -- recherche floue sur les noms (jeux cités par les joueurs)

create table if not exists games (
  bgg_id               integer primary key,          -- clé d'upsert
  name                 text not null,
  alternate_names      text[] not null default '{}',
  year_published       smallint,
  -- filtres stricts
  min_players          smallint,
  max_players          smallint,
  best_players         smallint[] not null default '{}',
  recommended_players  smallint[] not null default '{}',
  min_duration_min     integer,                      -- integer : certains wargames dépassent 32 767 min
  max_duration_min     integer,
  min_age              smallint,
  language_dependence  smallint,                      -- 1 (aucun texte) à 5 (injouable hors langue)
  bgg_weight           real,
  complexity           text check (complexity in ('easy','medium','hard')),
  mode                 text check (mode in ('competitive','cooperative','mixed')),
  solo                 boolean not null default false,
  deck_building        boolean not null default false,
  types                text[] not null default '{}',
  luck                 text check (luck in ('low','medium','high')),
  ai_review_fields     text[] not null default '{}',     -- champs à faire classer par l'IA (vidé une fois fait)
  themes               text[] not null default '{}',
  -- tri / affichage
  bgg_rating           real,
  bgg_bayes_rating     real,
  bgg_rank             integer,
  users_rated          integer,
  categories           text[] not null default '{}',
  mechanics            text[] not null default '{}',
  description          text,
  thumbnail            text,
  -- sémantique
  embedding            vector(1536),
  embedding_model      text default 'text-embedding-3-small@1536',
  fetched_at           timestamptz,
  updated_at           timestamptz not null default now()
);

-- Sécurité : sans RLS, la table serait lisible et modifiable par l'API publique (clé anon).
-- Avec RLS et sans policy, seuls le rôle postgres (connexion directe, nœud Postgres n8n)
-- et la clé service_role y ont accès.
alter table games enable row level security;

-- Index des filtres (pas d'index vectoriel : voir la note en bas)
create index if not exists games_players_idx  on games using gin (recommended_players);
create index if not exists games_duration_idx on games (max_duration_min);
create index if not exists games_age_idx      on games (min_age);
create index if not exists games_filters_idx  on games (complexity, mode);
create index if not exists games_themes_idx   on games using gin (themes);
create index if not exists games_name_trgm    on games using gin (name gin_trgm_ops);

-- Vocabulaire partagé (valeurs en anglais, libellés français) : source unique pour le formulaire,
-- les profils joueurs et les fiches de jeux. Le site et n8n lisent cette table.
create table if not exists vocabulary (  -- champs = clés des colonnes games / JSON
  field       text not null,          -- complexity | luck | mode | types | themes | experience (profil joueur)
  value       text not null,          -- valeur stockée / échangée (anglais)
  label_fr    text not null,          -- libellé affiché
  sort_order  smallint not null default 0,
  primary key (field, value)
);
alter table vocabulary enable row level security;
drop policy if exists "vocabulary lisible par tous" on vocabulary;
create policy "vocabulary lisible par tous" on vocabulary for select using (true);  -- lecture seule via l'API

delete from vocabulary where field in ('type', 'theme');  -- 1re version au singulier, remplacée par types / themes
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
on conflict (field, value) do update set label_fr = excluded.label_fr, sort_order = excluded.sort_order;

-- Recherche mixte appelée depuis n8n (nœud Postgres, ou RPC Supabase /rest/v1/rpc/search_games).
-- Tous les filtres sont optionnels : null = pas de filtre.
drop function if exists search_games;  -- évite les doublons si la signature change
create or replace function search_games(
  query_embedding  vector(1536),
  p_players        int     default null,
  p_max_duration   int     default null,
  p_complexities   text[]  default null,   -- ex. '{easy,medium}'
  p_modes          text[]  default null,   -- ex. '{cooperative,mixed}'
  p_max_luck       text    default null,   -- 'low' | 'medium' | 'high'
  p_min_age        int     default null,   -- âge du plus jeune joueur (filtre strict, décision du 8 déc.)
  p_max_language   int     default null,   -- ex. 2 si des joueurs ne lisent pas l'anglais
  p_exclude_ids    int[]   default '{}',
  p_themes         text[]  default '{}',   -- thèmes : bonus de tri, jamais filtre
  p_theme_boost    float   default 0.05,   -- bonus par thème commun, à régler sur de vraies requêtes
  p_limit          int     default 30
)
returns table (
  bgg_id int, name text, min_players smallint, max_players smallint,
  min_duration_min int, max_duration_min int, complexity text, mode text,
  luck text, themes text[], bgg_rating real, similarity float, theme_matches int
)
language sql stable as $$
  select * from (
    select g.bgg_id, g.name, g.min_players, g.max_players,
           g.min_duration_min, g.max_duration_min, g.complexity, g.mode,
           g.luck, g.themes, g.bgg_rating,
           1 - (g.embedding <=> query_embedding::vector(1536)) as similarity,
           cardinality(array(select unnest(g.themes) intersect select unnest(p_themes))) as theme_matches
    from games g
    where g.embedding is not null
      and (p_players is null
           or p_players = any(g.recommended_players)
           or (cardinality(g.recommended_players) = 0 and p_players between g.min_players and g.max_players))
      and (p_max_duration is null or g.max_duration_min <= p_max_duration)
      and (p_complexities is null or g.complexity = any(p_complexities))
      and (p_modes is null or g.mode = any(p_modes))
      -- ordre des niveaux lu dans vocabulary.sort_order (source unique, décision Tom 9 déc.)
      and (p_max_luck is null
           or (select v.sort_order from vocabulary v where v.field = 'luck' and v.value = g.luck)
              <= (select v.sort_order from vocabulary v where v.field = 'luck' and v.value = p_max_luck))
      and (p_min_age is null or g.min_age <= p_min_age)   -- strict : âge inconnu = exclu
      and (p_max_language is null or g.language_dependence is null or g.language_dependence <= p_max_language)
      and not (g.bgg_id = any(p_exclude_ids))
  ) r
  order by r.similarity + p_theme_boost * r.theme_matches desc, r.bgg_rating desc nulls last
  limit p_limit;
$$;

-- Jeux cités par les joueurs (« rejouer à Cthulhu ») et autocomplétion du formulaire :
-- recherche floue sur le nom et les titres alternatifs (titres français compris).
-- SECURITY DEFINER : le rôle site_reader peut l'appeler sans lire la table games.
drop function if exists find_games_by_name(text, int);
create function find_games_by_name(p_name text, p_limit int default 8)
returns table (bgg_id int, name text, year_published smallint, score real)
language sql stable security definer set search_path = public, extensions as $$
  select g.bgg_id, g.name, g.year_published,
         greatest(similarity(g.name, p_name),
                  coalesce((select max(similarity(a, p_name)) from unnest(g.alternate_names) a), 0)) as score
  from games g
  where length(trim(p_name)) >= 2
    and (g.name % p_name or g.name ilike '%' || p_name || '%'
         or exists (select 1 from unnest(g.alternate_names) a where a ilike '%' || p_name || '%'))
  order by (g.name ilike p_name || '%') desc, score desc, g.users_rated desc nulls last
  limit least(p_limit, 50);
$$;
revoke execute on function find_games_by_name(text, int) from public, anon, authenticated;

-- NOTE index vectoriel : les filtres stricts ramènent quelques centaines à quelques milliers de jeux ;
-- un calcul de distance exact sur ce sous-ensemble prend quelques millisecondes et ne perd aucun résultat.
-- Un index HNSW filtre APRÈS la recherche approximative (résultats manquants) et double la place prise.
-- À ajouter seulement si une recherche sans filtre devient lente :
-- create index on games using hnsw (embedding vector_cosine_ops);


-- Contrôle : valeurs présentes dans games mais absentes du vocabulaire (doit renvoyer 0 ligne).
create or replace view vocabulary_check with (security_invoker = true) as
  select 'themes' as field, t as value, count(*) as games from games, unnest(themes) t
   where not exists (select 1 from vocabulary v where v.field = 'themes' and v.value = t) group by t
  union all
  select 'types', t, count(*) from games, unnest(types) t
   where not exists (select 1 from vocabulary v where v.field = 'types' and v.value = t) group by t;
