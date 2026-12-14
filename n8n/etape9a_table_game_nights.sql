-- Création de la table « game_nights » : une ligne par soirée calculée par le workflow n8n.
-- À exécuter UNE seule fois dans Supabase (SQL Editor), avec le rôle postgres.
-- Exigence Jedha : les résultats sont stockés en PostgreSQL et on peut les interroger pendant la démo.

create table if not exists game_nights (                       -- « if not exists » : relancer le script ne casse rien (comme os.makedirs(exist_ok=True))
  id                    bigint generated always as identity primary key,  -- numéro unique donné automatiquement (comme l'id d'un modèle Django)
  created_at            timestamptz not null default now(),    -- date et heure d'enregistrement, remplies toutes seules
  party_id              text not null,                         -- identifiant de la soirée envoyé par le site (ex. soiree-2026-12-11-7c63f0)
  execution_id          text,                                  -- numéro de l'exécution n8n, pour retrouver le détail dans l'onglet Executions
  party_date            date,                                  -- date de la soirée (champ party.date de la requête)
  players_count         int,                                   -- nombre de joueurs
  request               jsonb not null,                        -- requête complète envoyée par le site (jsonb = JSON stocké et interrogeable)
  player_profiles       jsonb,                                 -- profils compris par l'IA (nœuds 2a et 2b)
  response              jsonb not null,                        -- réponse renvoyée au site (propositions, horaires, demandes écartées)
  metrics               jsonb,                                 -- compteurs d'évaluation (inventions jetées, doublons...)
  invented_tags_count   int,                                   -- copie de metrics : tags inventés par l'IA et jetés (colonne simple = requêtes faciles)
  invented_texts_count  int,                                   -- copie de metrics : textes de l'IA jetés car liés à un jeu ou rang inconnu
  proposed_games        text[]                                 -- noms des jeux proposés, sans doublon (text[] = liste de textes)
);

create index if not exists game_nights_created_at_idx          -- index = table des matières pour trier/filtrer vite par date
  on game_nights (created_at desc);                            -- desc : les soirées les plus récentes d'abord

alter table game_nights enable row level security;             -- RLS Supabase : sans règle, l'API publique (anon) ne voit rien ; le rôle postgres de n8n garde l'accès
