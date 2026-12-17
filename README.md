# Game Night – organisateur de soirée jeux

Projet de fin de parcours Jedha AI Essentials. L'organisateur saisit les joueurs et leurs envies ;
un workflow n8n (IA + base de jeux Supabase) propose jusqu'à 3 soirées avec horaires.

- **Site Django** : valide la saisie, appelle le webhook n8n côté serveur (en arrière-plan, protégé par jeton),
  affiche le résultat sur une page dédiée (`/soiree/<id>/`), avec des dés 3D pendant la préparation.
- **Archive** (réservée à l'équipe) : chaque demande et sa réponse (SQLite en local, Supabase en version hébergée),
  recherche par pseudo, jeu proposé ou mot d'un texte, filtres date et statut, pagination, relance ou annulation.
- **Fiabilité** (réservée à l'équipe, `/fiabilite/`) : évolution de la mesure E1 (profils justes, détail par champ,
  référence humaine), chargée avec `python manage.py import_measurements` (voir `eval/README.md`).
- **Workflow n8n** : 9 étapes (`n8n/`), l'IA extrait et rédige, Python note et planifie, aucun jeu inventé.
- **Base de jeux** : 31 918 jeux BGG classés, filtres SQL + recherche sémantique (pgvector), scripts dans `rag/`.

> 🧭 **Première installation (base + site + n8n), pas à pas : [INSTALLATION.md](INSTALLATION.md).**
> 🔄 **Mettre à jour une installation existante (Windows, Linux, macOS) : [INSTALLATION.md, « Mettre à jour »](INSTALLATION.md#mettre-à-jour-une-installation-existante).**

## Organisation du dépôt
| Dossier | Contenu |
|---|---|
| `config/`, `organizer/` | Site Django (réglages, app unique `organizer`) |
| `db/` | `create_site_schema.sql` : tables du site dans Supabase (version hébergée seulement) |
| `n8n/` | Export du workflow, code de chaque nœud, table `game_nights`, requêtes de démo (voir `n8n/README.md`) |
| `rag/` | Création et chargement de la base de jeux Supabase (voir `rag/README.md`, `rag/IMPORT.md`) |
| `eval/` | Évaluation chiffrée de l'IA (E1 : extraction des profils, voir `eval/README.md`) |
| `pitch/` | Texte à lire pendant la démo (`texte_demo.md`, moins de 3 minutes), à tenir à jour |

## Lancer en local
Commandes Mac / Linux ci-dessous ; Windows : voir [INSTALLATION.md](INSTALLATION.md), étape 5.
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # puis renseigner les variables (lu automatiquement par Django)
python manage.py migrate
python manage.py collectstatic --noinput   # fichiers statiques dans staticfiles/ (indispensable si DJANGO_DEBUG=0)
python manage.py createsuperuser   # un compte par membre de l'équipe (ou via /admin/)
python manage.py runserver
```
Ouvrir http://127.0.0.1:8000 (formulaire public). Résultat d'une soirée : http://127.0.0.1:8000/soiree/<id>/.
Archive : http://127.0.0.1:8000/archive/ (connexion requise, `ARCHIVE_PAGE_SIZE` soirées par page, 10 par défaut).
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
  une pastille d'en-tête prévient quand la soirée est prête. Si l'onglet est en arrière-plan, une notification du navigateur
  s'affiche aussi (« Votre soirée est prête ! » ou échec ; un clic ouvre le résultat). L'autorisation est demandée une seule fois,
  au clic sur « Préparer la soirée ». Elle ne fonctionne qu'en HTTPS ou sur `localhost` / `127.0.0.1` : sur une adresse
  `http://192.168…` ou si elle est refusée, rien ne s'affiche en plus (pastille, alerte et titre de l'onglet restent).
  Pour la réactiver après un refus : icône à gauche de l'adresse → Notifications → Autoriser. Seul le navigateur qui a fait la demande (ou un membre connecté) peut lire son état.
  Une soirée en préparation peut être annulée (pastille d'en-tête ou archive) : statut « Annulée ».
  Statuts : `pending` (en cours), `success`, `error`, `cancelled`.
  Limite : si le serveur redémarre pendant l'appel, la demande passe en erreur après `N8N_TIMEOUT_SECONDS` + 60 s.
  `WORKFLOW_ASYNC=0` : la page attend la réponse de n8n, comme avant.

## Où modifier quoi
- `organizer/services.py` : validation de la saisie et JSON envoyé à n8n (bloc 1), appel HTTP.
- `organizer/models.py` : modèle `PartyRequest` (l'archive).
- `organizer/templates/organizer/` : pages (accueil, résultat, archive, détail, connexion) ; `_title_dice.html` : dé 3D devant le titre ;
  `style.css` : thème ; `static/organizer/img/` : logo Game Night et favicon.
- `organizer/mock.py` : réponse d'exemple utilisée quand `N8N_WEBHOOK_URL=mock` (même format que le workflow).
- `organizer/templates/organizer/result.html` + `static/organizer/result.js` : page d'une soirée lancée (`/soiree/<id>/`) : dés, messages, résultat, JSON.
- `organizer/static/organizer/app.js` : formulaire ; `form-layout.js` : mise en page du formulaire ;
  `render.js` : affichage d'un résultat (cartes de jeu avec vignette BGG, pastilles mode, univers, types) ;
  `pending.js` : suivi de la demande en cours, bandeau et notification « soirée prête » (toutes les pages).
- Dés 3D pendant la préparation : source `organizer/dice_src/dice.js` (Three.js + cannon-es), servi compilé
  (`organizer/static/organizer/dice.bundle.js`, chargé seulement quand une demande part). Après modification :
  `cd organizer/dice_src && npm install && npm run build`. `MOCK_DELAY_SECONDS=20` (mode mock) pour les voir rouler.
- `SITE_THEME` : "jdr" (parchemin et taverne, par défaut, `theme-jdr.css`) ou "ludique" (`style.css` seul).
- `organizer/demo_scenarios.py` : les 15 scénarios du bouton « Scénario de démo » (affiché si `DEMO_SCENARIOS_ENABLED=1`, valeur par défaut ; `0` pour le masquer).
- `organizer/vocabulary.py` : lecture de la table `vocabulary`, autocomplétion des jeux, valeurs par défaut.
- `config/settings.py` : base de données (`DATABASE_URL`), délai max, nombre max de joueurs et de jeux par liste.
  Toutes les variables réglables sont listées et commentées dans `.env.example`.
- Tests : `organizer/tests/test_views.py` (`python manage.py test`). Tests des nœuds Python du workflow n8n : `python -m unittest discover -s n8n/tests -v` (voir `n8n/README.md`, « Tests des nœuds Python »).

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
3. `python manage.py migrate`, `python manage.py collectstatic --noinput`, puis `python manage.py createsuperuser` pour chaque membre de l'équipe.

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

## Réponse du workflow (nœud 8d, format actuel)
```json
{
  "party_id": "soiree-2026-12-12-a1b2c3", "status": "ok",
  "proposals": [{
    "rank": 1, "title": "Le meilleur pour tout le groupe", "reason": "Phrase écrite par l'IA",
    "players_without_favorite": [],
    "games": [{"bgg_id": 30549, "name": "Pandemic", "duration_min": 45, "duration_estimated": false,
               "rules_explanation_min": 10, "group_score": 7.5, "player_scores": {"Giao": 8, "Luc": 7},
               "players_satisfied": ["Giao", "Luc"], "owned_by": [],
               "bgg_url": "https://boardgamegeek.com/boardgame/30549", "buy_url": null,
               "mode": "cooperative", "types": ["strategy"], "themes": ["science_fiction"],
               "thumbnail": "https://…", "pitch": "Phrase de présentation écrite par l'IA"}],
    "schedule": [{"start": "20:00", "end": "20:10", "label": "Explication des règles : Pandemic"}]
  }],
  "rejected_requests": [{"nickname": "…", "message": "…"}],
  "player_profiles": ["profil fusionné de chaque joueur, affiché replié"],
  "metrics": {"invented_tags_count": 0, "tags_ai_skipped": false, "invented_texts_count": 0, "ai_parse_ok": true,
              "duplicates_removed_count": 0, "games_without_pitch": [],
              "ai_cost": {"currency": "USD", "prices_checked_on": "2026-12-14", "total_usd": 0.0034,
                          "input_tokens": 13700, "output_tokens": 2200,
                          "calls": [{"step": "2a. IA : profil depuis le texte", "player": "Giao", "model": "gpt-4o-mini",
                                     "input_tokens": 2400, "cached_tokens": 0, "output_tokens": 300,
                                     "cost_usd": 0.00054}]}}
}
```
- `metrics.ai_cost` (facultatif) : coût IA de la préparation, calculé en Python dans n8n à partir des tokens
  renvoyés par chaque appel (un par joueur au nœud 2a, puis embedding, tags, explications). Affiché dans le
  détail d'une soirée archivée ; les anciennes soirées sans ce champ n'affichent rien.
- `player_scores` : note de chaque joueur pour ce jeu (0 à 10, grille du nœud 6a), affichée sur la carte du jeu ;
  `group_score` = moyenne ; `players_satisfied` = joueurs à 7 ou plus. Les anciennes réponses sans `player_scores`
  affichent seulement « contents : … ».
- `metrics.tags_ai_skipped` : vrai quand personne n'a écrit de note (organisateur ni joueurs) ; l'appel IA 5a est alors sauté.
- Jusqu'à 3 propositions : « Le meilleur pour tout le groupe », « Chacun son coup de cœur »,
  « Avec les jeux de la table » (seulement si un joueur possède un jeu).
- Le planning (heures, durées, pause) est calculé en Python dans le workflow ; la page ne fait qu'afficher.
- La page n'affiche que les jeux renvoyés par le workflow (aucune invention côté site).
  Si le format diffère, elle affiche quand même la réponse brute.
- Délai max d'attente : `N8N_TIMEOUT_SECONDS` (180 s par défaut, les appels LLM sont lents).

### Réponse en cas d'erreur dans le workflow

Si un nœud plante, sa sortie d'erreur mène au nœud « Réponse erreur au site » (Respond to Webhook,
code HTTP 500), qui renvoie :
```json
{"status": "error", "error": {"step": "3c. Recherche des jeux", "message": "texte de l'erreur n8n"}}
```
Le site passe la soirée « En erreur » tout de suite et affiche
« Le workflow a échoué à l'étape « 3c. Recherche des jeux » : … », au lieu d'attendre `N8N_TIMEOUT_SECONDS`.
Le même JSON avec un code 200 est aussi reconnu, ainsi que l'erreur générique de n8n (`{"message": "..."}`).

## Licence / License

Copyright (c) 2026 Tom (tohugaby). Tous droits réservés / All rights reserved.
Code publié pour consultation uniquement : voir [LICENSE](LICENSE) et [CONTRIBUTING.md](CONTRIBUTING.md).
Code published for viewing only: see [LICENSE](LICENSE) and [CONTRIBUTING.md](CONTRIBUTING.md).
