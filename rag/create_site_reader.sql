-- Rôle en lecture seule pour le site Django (variable SUPABASE_DB_URL).
-- Remplacer MOT_DE_PASSE avant de lancer, dans l'éditeur SQL de Supabase.
-- Connexion (Session pooler) : postgresql://site_reader.<ref>:MOT_DE_PASSE@aws-0-<région>.pooler.supabase.com:5432/postgres
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'site_reader') then
    create role site_reader login password 'MOT_DE_PASSE';
  end if;
end $$;
grant usage on schema public to site_reader;
grant select on vocabulary to site_reader;   -- le vocabulaire
grant execute on function find_games_by_name(text, int) to site_reader;  -- autocomplétion des noms de jeux
-- Aucun accès direct à la table games.
