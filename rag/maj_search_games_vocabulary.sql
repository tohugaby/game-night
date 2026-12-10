-- Mise à jour de search_games dans Supabase (décision Tom du 9 déc.) : l'ordre des niveaux de hasard
-- est lu dans vocabulary.sort_order au lieu d'une liste écrite en dur.
-- À lancer une fois dans l'éditeur SQL de Supabase. Même fonction que la section 4 de schema.sql :
-- les commentaires détaillés ligne par ligne y sont identiques.
--
-- Recherche mixte appelée depuis n8n (nœud Postgres, ou RPC Supabase /rest/v1/rpc/search_games).
-- Tous les filtres sont optionnels : null = pas de filtre.
-- Une fonction SQL = une def Python stockée dans la base ; les paramètres ont des valeurs par défaut
-- et peuvent être passés par nom avec « => » (comme des kwargs).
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
