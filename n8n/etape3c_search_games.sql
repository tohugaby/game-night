-- Nœud « 3c. Recherche des jeux » (Postgres, Execute a SQL query)
-- n8n envoie UN seul paramètre ($1) : un texte JSON de la forme
--   {"embedding": [0.01, ...], "filters": {les hard_filters du nœud 3a}, "themes": ["economy", ...]}

-- Étape 1 : on lit le paramètre une seule fois et on le range dans « input.params »
with input as (                        -- « input » = petit résultat intermédiaire (une ligne)
  select $1::jsonb as params           -- $1 = le texte envoyé par n8n ; ::jsonb le transforme en JSON lisible par Postgres
)

-- Étape 2 : on appelle la fonction search_games et on renvoie toutes ses colonnes
select found_games.*                   -- toutes les colonnes renvoyées (bgg_id, name, durée, similarity...)
from input,                            -- on rend « input » disponible pour la suite
     search_games(                     -- la fonction de schema.sql : filtres stricts puis tri par proximité de sens
  -- Le vecteur des envies du groupe (nœud 3b).
  -- ->> lit la clé en texte "[0.01, ...]", ::vector le convertit au format pgvector.
  query_embedding => (input.params->>'embedding')::vector,

  -- Nombre de joueurs. -> descend dans "filters" (reste du JSON), ->> lit la valeur en texte, ::int la convertit en entier.
  p_players       => (input.params->'filters'->>'p_players')::int,

  -- Durée max d'une partie, en minutes (null si personne n'a fixé de limite : pas de filtre).
  p_max_duration  => (input.params->'filters'->>'p_max_duration')::int,

  -- Âge du plus jeune joueur : le jeu doit être autorisé à cet âge.
  p_min_age       => (input.params->'filters'->>'p_min_age')::int,

  -- Complexités acceptées, ex. ["easy"] -> {easy}.
  -- Si personne n'a donné de plafond, la valeur JSON est null : on renvoie null (= pas de filtre)
  -- au lieu de tenter de lire une liste qui n'existe pas (ce qui ferait planter la requête).
  p_complexities  => case when jsonb_typeof(input.params->'filters'->'p_complexities') = 'array'
                          then array(select jsonb_array_elements_text(input.params->'filters'->'p_complexities'))
                     end,

  -- Plafond de hasard ('low', 'medium', 'high' ou null). ->> donne directement du texte, aucune conversion.
  p_max_luck      => input.params->'filters'->>'p_max_luck',

  -- bgg_id des jeux à éviter. coalesce(..., '[]') remplace une valeur absente par une liste vide,
  -- jsonb_array_elements_text sort chaque élément, array(...) en fait une liste, ::int[] des entiers.
  p_exclude_ids   => array(select jsonb_array_elements_text(coalesce(input.params->'filters'->'p_exclude_ids', '[]')))::int[],

  -- Thèmes préférés du groupe : ils ne filtrent pas, ils donnent un petit bonus de classement.
  p_themes        => array(select jsonb_array_elements_text(coalesce(input.params->'themes', '[]')))
) as found_games;                      -- « found_games » = nom donné au résultat de la fonction (utilisé dans le select)
