-- Nœud « 9a. Enregistrement de la soirée » (Postgres, Execute a SQL query), placé APRÈS « 8e. Réponse au site »
-- But : écrire une ligne dans game_nights avec la requête du site, la réponse et les compteurs.
-- n8n envoie UN paramètre ($1), un texte JSON : {"party_id": ..., "execution_id": ..., "request": {...}, "response": {...}}

with input as (                                                -- étape 1 : résultat intermédiaire nommé « input »
  select $1::jsonb as params                                   -- $1 (texte envoyé par n8n) converti en JSON, rangé dans la colonne « params »
)
insert into game_nights (                                      -- étape 2 : on ajoute une ligne dans la table, colonnes dans cet ordre :
  party_id, execution_id, party_date, players_count,
  request, player_profiles, response, metrics,
  invented_tags_count, invented_texts_count, proposed_games
)
select
  params->>'party_id',                                         -- party_id en texte (->> = lire une clé et la rendre en texte)
  params->>'execution_id',                                     -- numéro d'exécution n8n
  (params->'request'->'party'->>'date')::date,                 -- date de la soirée : request.party.date, convertie en date (:: = conversion)
  jsonb_array_length(params->'request'->'players'),            -- nombre de joueurs = longueur de la liste request.players (comme len())
  params->'request',                                           -- requête complète, gardée en JSON (-> = lire une clé et la garder en JSON)
  params->'response'->'player_profiles',                       -- profils des joueurs
  (params->'response') - 'player_profiles',                    -- réponse SANS les profils (« - 'clé' » retire une clé, comme dict.pop) ; parenthèses obligatoires : « - » passe avant « -> »
  params->'response'->'metrics',                               -- compteurs d'évaluation
  (params->'response'->'metrics'->>'invented_tags_count')::int,   -- tags inventés, en entier
  (params->'response'->'metrics'->>'invented_texts_count')::int,  -- textes inventés, en entier
  array(                                                       -- liste des noms de jeux proposés, sans doublon :
    select distinct game.item->>'name'                         --   le nom de chaque jeu, distinct = sans doublon (comme set())
    from jsonb_array_elements(params->'response'->'proposals') as proposal(item),  --   une ligne par proposition (« item » = la proposition)
         jsonb_array_elements(proposal.item->'games') as game(item)                --   puis une ligne par jeu de cette proposition
  )
from input                                                     -- on lit tout cela dans « input »
returning id, party_id, created_at;                            -- on renvoie à n8n la ligne créée (pour vérifier dans le nœud)
