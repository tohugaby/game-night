-- Nœud « 6e-1. Descriptions des jeux retenus » (Postgres, Execute a SQL query)
-- But : lire la description BGG des jeux retenus par le planning (6d), pour que l'IA écrive ses phrases
--       à partir de ce texte (les « documents retrouvés » du RAG) et pas de sa mémoire.
-- n8n envoie UN paramètre ($1), un texte JSON : la liste des bgg_id, par exemple [366067, 178900, 302876]
-- Résultat : UNE seule ligne (donc un seul élément n8n), avec la colonne « games » = liste JSON des jeux.
-- Ajout du 12 déc. : mode, types, themes et thumbnail de chaque jeu, recopiés par 6e-3 pour les cartes du site.

select json_agg(                                             -- json_agg rassemble toutes les lignes en UNE liste JSON (comme [ ... for game in games ])
         json_build_object(                                  -- json_build_object fabrique un objet JSON (comme un dict Python)
           'bgg_id', game.bgg_id,                            -- clé « bgg_id » : identifiant BGG du jeu
           'name', game.name,                                -- clé « name » : nom du jeu
           'description', left(game.description, 700),       -- clé « description » : les 700 premiers caractères (left = texte[:700])
           'mode', game.mode,                                -- clé « mode » : 'competitive', 'cooperative', 'mixed' (ou null si inconnu)
           'types', game.types,                              -- clé « types » : liste de types, ex. ["strategy", "family"]
           'themes', game.themes,                            -- clé « themes » : liste d'univers, ex. ["fantasy", "adventure"]
           'thumbnail', game.thumbnail                       -- clé « thumbnail » : adresse de la vignette BGG (ou null si absente)
         )
       ) as games                                            -- la liste obtenue s'appelle « games »
from games as game                                           -- la table des jeux ; « game » = le jeu de la ligne en cours
where game.bgg_id in (                                       -- on garde les jeux dont le bgg_id est dans la liste envoyée par n8n :
  select jsonb_array_elements_text($1::jsonb)::int           --   $1 converti en JSON, déplié en lignes (une par bgg_id), puis converti en entier
);
