-- Nœud « 6c-2. Détails des jeux » (Postgres, Execute a SQL query)
-- But : lire la fiche des jeux candidats (recherche 6b) ET des jeux cités par les joueurs, grâce à leur bgg_id :
--       catégories et mécaniques BGG (pour que l'IA sache ce qu'on fait dans le jeu),
--       et, pour chacun, les filtres stricts qu'il ne respecte pas (blocked_by vide = jouable ce soir).
-- n8n envoie UN paramètre ($1), un texte JSON :
--   {"ids": [178900, ...], "names": ["dune imperium", ...], "filters": {les hard_filters du nœud 5}}
--   ids = bgg_id déjà connus (candidats 6b + jeux du formulaire) ; names = jeux cités dans le texte libre, sans bgg_id.

with input as (                                                -- étape 1 : résultat intermédiaire nommé « input »
  select $1::jsonb as params                                   -- $1 (texte envoyé par n8n) converti en JSON, rangé dans la colonne « params »
),                                                             -- la virgule annonce un 2e résultat intermédiaire
rules as (                                                     -- étape 2 : « rules » = les filtres, convertis une seule fois
  select (params->'filters'->>'p_players')::int       as players,       -- nombre de joueurs, en entier
         (params->'filters'->>'p_max_duration')::int  as max_duration,  -- durée max d'une partie (min), ou null
         (params->'filters'->>'p_min_age')::int       as min_age,       -- âge du plus jeune joueur
         case when jsonb_typeof(params->'filters'->'p_complexities') = 'array'          -- si la complexité est une liste JSON...
              then array(select jsonb_array_elements_text(params->'filters'->'p_complexities'))  -- ...on la convertit en liste Postgres
         end                                          as complexities,  -- sinon null (= pas de filtre)
         params->'filters'->>'p_max_luck'             as max_luck,      -- plafond de hasard en texte ('low', 'medium', 'high') ou null
         array(select jsonb_array_elements_text(coalesce(params->'filters'->'p_exclude_ids', '[]')))::int[]
                                                      as exclude_ids,   -- bgg_id des jeux à éviter (liste vide si absente)
         array(select jsonb_array_elements_text(coalesce(params->'ids', '[]')))::int[]
                                                      as ids,           -- bgg_id des jeux demandés : candidats + cités (liste vide si absente)
         array(select jsonb_array_elements_text(coalesce(params->'names', '[]')))
                                                      as names          -- noms cités dans le texte libre, à retrouver (liste vide si absente)
  from input                                                   -- on lit tout cela dans « input »
),                                                             -- la virgule annonce un 3e résultat intermédiaire
name_matches as (                                              -- étape 2 bis : pour chaque nom cité, le jeu de la base qui lui ressemble le plus
  select cited.cited_name, best_game.bgg_id                    -- le nom tel qu'écrit par le joueur, et le bgg_id trouvé
  from rules,                                                  -- on lit la liste « names » préparée dans « rules »
       unnest(rules.names) as cited(cited_name)                -- une ligne par nom cité (comme « for cited_name in names »)
  cross join lateral (                                         -- pour CHAQUE nom cité, on lance la sous-requête ci-dessous
    select game.bgg_id,                                        -- identifiant du jeu comparé
           greatest(                                           -- greatest = max() : la meilleure des deux ressemblances
             similarity(game.name, cited.cited_name),          --   ressemblance avec le nom principal (0 à 1, ignore majuscules et ponctuation)
             coalesce((select max(similarity(alt_name, cited.cited_name))  --   meilleure ressemblance parmi les titres alternatifs (français...)
                       from unnest(game.alternate_names) as alt_name), 0)  --   un titre alternatif par ligne ; 0 si la liste est vide
           ) as score                                          -- score final du jeu pour ce nom
    from games as game                                         -- la table des jeux
    order by score desc,                                       -- le plus ressemblant d'abord
             game.users_rated desc nulls last                  -- à égalité, le plus connu : le jeu de base plutôt qu'une réédition
    limit 1                                                    -- on ne garde que le meilleur
  ) as best_game                                               -- « best_game » = le meilleur jeu pour ce nom
  where best_game.score >= 0.5                                 -- en dessous de 0,5 : trop différent, on considère le jeu introuvable
)                                                              -- fin des résultats intermédiaires

-- étape 3 : la requête principale, une ligne par jeu demandé
select game.bgg_id, game.name,                                       -- identifiant BGG et nom du jeu
       array(select name_match.cited_name from name_matches as name_match  -- les noms cités dans le texte qui ont mené à ce jeu...
             where name_match.bgg_id = game.bgg_id) as cited_names,        -- ...(liste vide pour un jeu trouvé par son bgg_id), lue par 6c-3
       game.min_players, game.max_players,                           -- nombre de joueurs min et max
       game.min_duration_min, game.max_duration_min,                 -- durée min et max d'une partie (0 = inconnue)
       game.complexity, game.mode, game.luck,                           -- complexité, mode (coop, compétitif...), part de hasard
       game.themes, game.bgg_rating,                                 -- thèmes et note moyenne BGG
       game.categories, game.mechanics,                              -- catégories BGG (ex. Music, Humor) et mécaniques (ex. Drawing, Team-Based Game)
       array_remove(array[                                     -- on construit une liste, puis on en retire les null
         case when rules.players is not null                       -- filtre « nombre de joueurs », seulement s'il est donné :
               and not (rules.players = any(game.recommended_players)  --   le nombre n'est pas dans ceux recommandés par BGG...
                        or (cardinality(game.recommended_players) = 0          --   ...et, si BGG n'a pas de recommandation,
                            and rules.players between game.min_players and game.max_players))  --   il n'est pas non plus entre le min et le max
              then 'players' end,                              --   => le jeu est bloqué par « players »
         case when rules.max_duration is not null                  -- filtre « durée », seulement s'il est donné :
               and game.max_duration_min > rules.max_duration         --   la partie dure plus que le maximum demandé
              then 'duration' end,                             --   => bloqué par « duration »
         case when rules.min_age is not null                       -- filtre « âge », seulement s'il est donné :
               and (game.min_age is null                          --   âge du jeu inconnu (règle stricte du 8 déc. : exclu)...
                    or game.min_age > rules.min_age)                  --   ...ou âge minimum du jeu supérieur à celui du plus jeune joueur
              then 'age' end,                                  --   => bloqué par « age »
         case when rules.complexities is not null                  -- filtre « complexité », seulement s'il est donné :
               and not (game.complexity = any(rules.complexities))    --   la complexité du jeu n'est pas dans la liste acceptée
              then 'complexity' end,                           --   => bloqué par « complexity »
         case when rules.max_luck is not null                      -- filtre « hasard », seulement s'il est donné :
               and (select sort_order from vocabulary where field = 'luck' and value = game.luck)        --   rang du hasard du jeu (1, 2, 3)...
                 > (select sort_order from vocabulary where field = 'luck' and value = rules.max_luck)    --   ...supérieur au rang du plafond
              then 'luck' end,                                 --   => bloqué par « luck »
         case when game.bgg_id = any(rules.exclude_ids)               -- le jeu fait partie des jeux à éviter d'un joueur
              then 'avoided' end                               --   => bloqué par « avoided »
       ], null) as blocked_by                                  -- résultat : liste des filtres violés ({} = aucun, jouable)
from rules                                                     -- la ligne des filtres préparée plus haut (« rules »)
join games as game                                             -- la table des jeux ; « game » = le jeu de la ligne en cours
  on game.bgg_id = any(rules.ids)                                     -- on garde les jeux dont le bgg_id est dans la liste demandée...
  or game.bgg_id in (select name_match.bgg_id from name_matches as name_match);  -- ...et ceux retrouvés par leur nom (étape 2 bis)
