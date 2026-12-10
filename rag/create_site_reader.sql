-- Rôle en lecture seule pour le site Django (variable SUPABASE_DB_URL).
-- Remplacer MOT_DE_PASSE avant de lancer, dans l'éditeur SQL de Supabase.
-- Connexion (Session pooler) : postgresql://site_reader.<ref>:MOT_DE_PASSE@aws-0-<région>.pooler.supabase.com:5432/postgres
-- Un rôle Postgres = un compte de connexion (utilisateur) avec ses propres droits.

-- « do $$ ... $$ » exécute un petit bloc de code procédural (langage plpgsql) une seule fois,
-- ici pour faire un « if » : le SQL simple n'a pas de « create role if not exists ».
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'site_reader') then  -- pg_roles = liste des rôles existants
    create role site_reader login password 'MOT_DE_PASSE';                   -- login = peut se connecter
  end if;
end $$;
grant usage on schema public to site_reader;  -- droit d'« entrer » dans le schéma public (sans lire aucune table pour autant)
grant select on vocabulary to site_reader;   -- le vocabulaire : lecture seule (select), pas d'insert/update/delete
grant execute on function find_games_by_name(text, int) to site_reader;  -- autocomplétion des noms de jeux (la fonction lit games pour lui, voir security definer)
-- Aucun accès direct à la table games.
