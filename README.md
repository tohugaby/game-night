# Organisateur de soirée jeux – site Django

Page où l'organisateur saisit les joueurs et leurs envies. Django valide la saisie,
appelle le webhook n8n côté serveur, puis affiche les propositions renvoyées.
Chaque demande et sa réponse sont archivées (SQLite) ; l'archive, réservée à l'équipe,
permet de chercher par pseudo, jeu proposé ou mot d'un texte, de filtrer par date et statut,
de revoir le résultat et de relancer une demande.

## Lancer en local
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # puis renseigner N8N_WEBHOOK_URL (ou laisser "mock")
set -a && source .env && set +a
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
- Protection optionnelle : Header Auth sur le Webhook, avec `N8N_WEBHOOK_AUTH_HEADER` / `N8N_WEBHOOK_AUTH_VALUE`.

## Où modifier quoi
- `organizer/services.py` : validation de la saisie et JSON envoyé à n8n (bloc 1), appel HTTP.
- `organizer/models.py` : modèle `PartyRequest` (l'archive).
- `organizer/templates/organizer/` : pages (accueil, archive, détail, connexion) ; `style.css` : thème.
- `organizer/mock.py` : réponse d'exemple (format supposé du bloc 5).
- `organizer/static/organizer/app.js` : formulaire ; `render.js` : affichage d'un résultat (accueil et archive).
- `SITE_THEME` : "jdr" (parchemin et taverne, par défaut, `theme-jdr.css`) ou "ludique" (`style.css` seul).
- `organizer/vocabulary.py` : lecture de la table `vocabulary`, autocomplétion des jeux, valeurs par défaut.
- `config/settings.py` : délai max, nombre max de joueurs et de jeux par liste.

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

## HYPOTHÈSES (à valider en équipe)
- URL du webhook inconnue : configurable, "mock" par défaut.
- Format attendu en retour (bloc 5, encore « à trancher ») :
  `{"party_id", "proposals": [{"rank", "title", "reason", "games": [{"bgg_id", "name", "duration_min", "rules_explanation_min", "players_satisfied", "bgg_url", "buy_url"}], "schedule": [{"start", "end", "label"}]}], "rejected_requests": [{"nickname", "message"}], "player_profiles": [profil du bloc 2]}`
  Si le format diffère, la page affiche quand même la réponse brute.
- Le planning (heures, durées) est calculé dans le workflow en Python ; la page ne fait qu'afficher.
- La page n'affiche que les jeux renvoyés par le workflow (aucune invention côté site).
- Délai max d'attente : 180 s (les appels LLM sont lents).
