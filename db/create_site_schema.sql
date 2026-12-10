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

-- « do $$ ... $$ » exécute un petit bloc de code procédural (plpgsql) une seule fois, pour faire un « if » :
-- le SQL simple n'a pas de « create role if not exists ». Un rôle = un compte de connexion.
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'site_app') then  -- pg_roles = liste des rôles existants
    create role site_app login password 'MOT_DE_PASSE';                   -- login = peut se connecter
  end if;
end $$;

-- Schéma possédé par postgres (sur Supabase, postgres n'est pas superutilisateur et ne peut pas
-- donner un schéma à un autre rôle) ; site_app y reçoit le droit de créer ses tables, dont il sera propriétaire.
-- Un schéma = un dossier de tables dans la base (public, site...), comme un namespace.
create schema if not exists site;                -- ne fait rien si le schéma existe déjà
grant usage, create on schema site to site_app;  -- usage = y accéder ; create = y créer des tables (lancé par migrate)

-- Lecture du vocabulaire et autocomplétion, comme site_reader : la même URL peut servir pour SUPABASE_DB_URL.
grant site_reader to site_app;   -- site_app devient membre de site_reader et hérite de tous ses droits (comme un groupe Django)

-- Aucune création d'objet dans public (base de jeux).
revoke create on schema public from site_app;   -- revoke = retirer un droit (l'inverse de grant)

-- Tables Django dans `site` ; `public` reste lisible pour vocabulary et find_games_by_name.
alter role site_app set search_path = site, public;   -- à chaque connexion : chercher les tables d'abord dans site, puis dans public (comme sys.path)

-- Vérification : doit renvoyer « true | true ».
-- has_schema_privilege(rôle, schéma, droit) renvoie true/false ; « not » inverse le second test.
select has_schema_privilege('site_app', 'site', 'CREATE') as create_site,           -- site_app peut créer dans site
       not has_schema_privilege('site_app', 'public', 'CREATE') as no_create_public; -- site_app ne peut PAS créer dans public
