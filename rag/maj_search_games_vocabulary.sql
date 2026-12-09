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
