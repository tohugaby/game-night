-- Tables du site Django dans le même projet Supabase que la base de jeux.
-- À lancer une fois, dans l'éditeur SQL de Supabase, APRÈS rag/schema.sql et rag/create_site_reader.sql.
-- Remplacer MOT_DE_PASSE avant de lancer (ne jamais l'écrire dans le dépôt).
--
-- Résultat :
--   - schéma `site` : tables Django (archive des demandes, comptes, sessions), créées par le rôle `site_app` ;
--   - rôle `site_app` : crée et modifie ses tables dans `site`, hérite des droits de lecture de `site_reader`
--     (vocabulary + find_games_by_name), sans aucun droit d'écriture sur la base de jeux (schéma public) ;
--   - le schéma `site` n'est pas exposé par l'API REST de Supabase (seul `public` l'est par défaut).
--
-- Connexion Django (DATABASE_URL), Session pooler (port 5432, compatible IPv4) :
--   postgresql://site_app.<ref>:MOT_DE_PASSE@aws-0-<région>.pooler.supabase.com:5432/postgres

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'site_app') then
    create role site_app login password 'MOT_DE_PASSE';
  end if;
end $$;

-- Schéma possédé par postgres (sur Supabase, postgres n'est pas superutilisateur et ne peut pas
-- donner un schéma à un autre rôle) ; site_app y reçoit le droit de créer ses tables, dont il sera propriétaire.
create schema if not exists site;
grant usage, create on schema site to site_app;

-- Lecture du vocabulaire et autocomplétion, comme site_reader : la même URL peut servir pour SUPABASE_DB_URL.
grant site_reader to site_app;

-- Aucune création d'objet dans public (base de jeux).
revoke create on schema public from site_app;

-- Tables Django dans `site` ; `public` reste lisible pour vocabulary et find_games_by_name.
alter role site_app set search_path = site, public;

-- Vérification : doit renvoyer « true | true ».
select has_schema_privilege('site_app', 'site', 'CREATE') as create_site,
       not has_schema_privilege('site_app', 'public', 'CREATE') as no_create_public;
