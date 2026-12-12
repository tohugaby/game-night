# Game Night – site Django (organisateur de soirée jeux)

Page où l'organisateur saisit les joueurs et leurs envies. Django valide la saisie,
appelle le webhook n8n côté serveur, puis affiche les propositions renvoyées.
Chaque demande et sa réponse sont archivées (SQLite en local, Supabase en version hébergée) ; l'archive, réservée à l'équipe,
permet de chercher par pseudo, jeu proposé ou mot d'un texte, de filtrer par date et statut,
de revoir le résultat et de relancer une demande.

> 🧭 **Première installation (base + site + n8n), pas à pas : voir [INSTALLATION.md](INSTALLATION.md).**

## Lancer en local
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # puis renseigner les variables (lu automatiquement par Django)
python manage.py migrate
python manage.py createsuperuser   # un compte par membre de l'équipe (ou via /admin/)
python manage.py runserver
```
Ouvrir http://127.0.0.1:8000 (formulaire public). Archive : http://127.0.0.1:8000/archive/ (connexion requise).
Admin Django : http://127.0.0.1:8000/admin/ (comptes de l'équipe, demandes en lecture seule). Tests : `python manage.py test`.

## Brancher n8n
- `N8N_WEBHOOK_URL` : URL du nœud Webhook (méthode POST). URL "Test" pendant le dev, "Production" une fois le workflow activé.
- Le nœud Webhook doit répondre avec le résultat final : option « Respond : Using 'Respond to Webhook' node »,
  et un nœud « Respond to Webhook » en fin de workflow qui renvoie le JSON du bloc 5.
- Pas de CORS à régler : c'est le serveur Django qui appelle n8n, pas le navigateur.
- Protection par jeton (recommandée en production) :
  1. Générer un jeton : `openssl rand -hex 32` (ou `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`).
  2. n8n, nœud Webhook : *Authentication* = **Header Auth**, credential avec le nom `X-Webhook-Token` et le jeton en valeur.
  3. Site : `N8N_WEBHOOK_TOKEN=<le jeton>` dans `.env`. Django envoie l'en-tête `X-Webhook-Token` à chaque appel (rien si vide).
  4. Sans jeton ou avec un mauvais jeton, n8n répond 403 et la page affiche un message qui l'explique.
  Le jeton reste dans `.env` (non committé) et n'est jamais écrit dans les journaux.
- Appel en arrière-plan (`WORKFLOW_ASYNC=1`, par défaut) : Django enregistre la demande (`pending`), appelle n8n
  dans un thread et répond tout de suite. Le navigateur lit `/api/plan/<id>/` toutes les 3 s ; on peut changer de page,
  une pastille d'en-tête prévient quand la soirée est prête. Seul le navigateur qui a fait la demande (ou un membre connecté) peut lire son état.
  Limite : si le serveur redémarre pendant l'appel, la demande passe en erreur après `N8N_TIMEOUT_SECONDS` + 60 s.
  `WORKFLOW_ASYNC=0` : la page attend la réponse de n8n, comme avant.

## Où modifier quoi
- `organizer/services.py` : validation de la saisie et JSON envoyé à n8n (bloc 1), appel HTTP.
- `organizer/models.py` : modèle `PartyRequest` (l'archive).
- `organizer/templates/organizer/` : pages (accueil, archive, détail, connexion) ; `style.css` : thème.
- `organizer/mock.py` : réponse d'exemple (format supposé du bloc 5).
- `organizer/templates/organizer/result.html` + `static/organizer/result.js` : page d'une soirée lancée (`/soiree/<id>/`) : dés, messages, résultat, JSON.
- `organizer/static/organizer/app.js` : formulaire ; `render.js` : affichage d'un résultat (accueil et archive) ;
  `pending.js` : suivi de la demande en cours et bandeau « soirée prête » (toutes les pages).
- Dés 3D pendant la préparation : source `organizer/dice_src/dice.js` (Three.js + cannon-es), servi compilé
  (`organizer/static/organizer/dice.bundle.js`, chargé seulement quand une demande part). Après modification :
  `cd organizer/dice_src && npm install && npm run build`. `MOCK_DELAY_SECONDS=20` (mode mock) pour les voir rouler.
- `SITE_THEME` : "jdr" (parchemin et taverne, par défaut, `theme-jdr.css`) ou "ludique" (`style.css` seul).
- `organizer/demo_scenarios.py` : les 5 scénarios du bouton « Scénario de démo » (affiché si `DEMO_SCENARIOS_ENABLED=1`, valeur par défaut ; `0` pour le masquer).
- `organizer/vocabulary.py` : lecture de la table `vocabulary`, autocomplétion des jeux, valeurs par défaut.
- `config/settings.py` : base de données (`DATABASE_URL`), délai max, nombre max de joueurs et de jeux par liste.

## Contrat JSON envoyé à n8n (V1, arrêté le 8 déc. 2026)
Valeurs en anglais, libellés affichés en français. Seuls `nickname` et `age` sont obligatoires ;
`null` = indifférent (aucune case cochée = `null`) ; listes de jeux vides = `[]`.
```json
{
  "party": {"party_id": "soiree-2026-12-12-a1b2c3", "date": "2026-12-12", "start_time": "20:00",
            "end_time": "01:00", "organizer_note": "Chez Régis"},
  "players": [{
    "nickname": "Giao", "text": "Je veux bien refaire un Cthulhu", "player_info_source": "formulaire",
    "player_info": {
      "age": 34, "experience": "expert", "preferred_mode": "cooperative",
      "preferred_types": ["thematic"], "preferred_themes": ["horror"],
      "complexity": "medium", "luck": "low", "max_game_duration_min": 90,
      "owned_games": [{"bgg_id": 13, "name": "Catan"}],
      "games_to_replay": [{"bgg_id": 205059, "name": "Mansions of Madness: Second Edition"}],
      "games_to_try": [], "games_to_avoid": []
    }
  }]
}
```
- `end_time` antérieure à `start_time` = soirée qui finit après minuit (le calcul de durée se fait en Python dans n8n).
- Valeurs autorisées : table Supabase `vocabulary` (experience, mode → `preferred_mode`, complexity, luck, types, themes).
- Jeux : choisis par autocomplétion dans la table `games` (fonction `find_games_by_name`), envoyés avec leur `bgg_id`.

## Base de jeux Supabase (lecture seule)
- Les scripts qui créent et remplissent cette base sont dans `rag/` (dépendances à part, voir `rag/README.md`).
- `SUPABASE_DB_URL` : URL Postgres du rôle `site_reader` (créé par `rag/create_site_reader.sql`, après `rag/schema.sql`) :
  `postgresql://site_reader.<ref>:<mot de passe>@aws-0-<région>.pooler.supabase.com:5432/postgres`.
- Le site lit `vocabulary` (cache 10 min, `VOCABULARY_CACHE_SECONDS`) et appelle `find_games_by_name` pour l'autocomplétion.
- Sans cette variable (ou si la base ne répond pas) : liste de valeurs par défaut et petit catalogue de démo (~20 jeux).

## Tables du site dans Supabase (version hébergée)
En local, rien à faire : sans `DATABASE_URL`, Django utilise SQLite (`db.sqlite3`).
Pour la version hébergée, les tables du site (archive, comptes, sessions) vont dans le même projet Supabase
que la base de jeux, mais dans un schéma à part (`site`) et avec un rôle à part (`site_app`) :
- `site_app` crée et modifie ses tables dans `site` ; il lit `vocabulary` et appelle `find_games_by_name`
  (droits hérités de `site_reader`) ; il ne peut ni modifier ni lire directement la table `games`.
- Le schéma `site` n'est pas exposé par l'API REST de Supabase.

Mise en place (une seule fois) :
1. Éditeur SQL de Supabase : lancer `db/create_site_schema.sql` (après `rag/schema.sql` et
   `rag/create_site_reader.sql`), en remplaçant `MOT_DE_PASSE`.
2. Renseigner `DATABASE_URL` (Session pooler, port 5432, compatible IPv4) :
   `postgresql://site_app.<ref>:<mot de passe>@aws-0-<région>.pooler.supabase.com:5432/postgres`.
   Un mot de passe avec des caractères spéciaux (`@`, `:`, `/`, `#`…) doit être encodé (ex. `@` → `%40`).
   La même URL peut servir pour `SUPABASE_DB_URL`.
3. `python manage.py migrate`, puis `python manage.py createsuperuser` pour chaque membre de l'équipe.

Reprendre l'archive locale et les comptes (facultatif, juste après `migrate`, à la place de `createsuperuser`) :
```bash
python manage.py dumpdata organizer auth.user --indent 2 > archive.json   # sans DATABASE_URL (SQLite)
DATABASE_URL=... python manage.py loaddata archive.json                    # vers Supabase
```
- `DATABASE_SCHEMA` (défaut `site`) : schéma utilisé par Django sur Postgres.
- Quota : le plan gratuit est limité à 500 Mo pour tout le projet ; la base de jeux en prend la plus grosse part,
  les tables du site restent légères. Taille par schéma :
  `select schemaname, pg_size_pretty(sum(pg_total_relation_size(schemaname||'.'||tablename))) from pg_tables where schemaname in ('public','site') group by 1;`
- Les tests (`python manage.py test`) tournent toujours sur SQLite, même si `DATABASE_URL` est renseignée
  (le rôle `site_app` ne peut pas créer de base de test).

## HYPOTHÈSES (à valider en équipe)
- URL du webhook inconnue : configurable, "mock" par défaut.
- Format attendu en retour (bloc 5, encore « à trancher ») :
  `{"party_id", "proposals": [{"rank", "title", "reason", "games": [{"bgg_id", "name", "mode", "types", "themes", "thumbnail", "duration_min", "rules_explanation_min", "players_satisfied", "bgg_url", "buy_url"}], "schedule": [{"start", "end", "label"}]}], "rejected_requests": [{"nickname", "message"}], "player_profiles": [profil du bloc 2]}`
  Si le format diffère, la page affiche quand même la réponse brute.
- Le planning (heures, durées) est calculé dans le workflow en Python ; la page ne fait qu'afficher.
- La page n'affiche que les jeux renvoyés par le workflow (aucune invention côté site).
- Délai max d'attente : 180 s (les appels LLM sont lents).
