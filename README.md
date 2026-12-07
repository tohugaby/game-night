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
- `config/settings.py` : durées proposées, modes de saisie (`ENABLED_INPUT_MODES`, "A" par défaut), délai max.

## HYPOTHÈSES (à valider en équipe)
- URL du webhook inconnue : configurable, "mock" par défaut.
- Format envoyé à n8n (bloc 1) :
  `{"party": {"party_id", "date", "start_time", "total_duration_min"}, "input_mode": "A", "players": [{"nickname", "text"}], "organizer_text": null}`
- Format attendu en retour (bloc 5, encore « à trancher ») :
  `{"party_id", "proposals": [{"rank", "title", "reason", "games": [{"bgg_id", "name", "duration_min", "rules_explanation_min", "players_satisfied", "bgg_url", "buy_url"}], "schedule": [{"start", "end", "label"}]}], "rejected_requests": [{"nickname", "message"}], "player_profiles": [profil du bloc 2]}`
  Si le format diffère, la page affiche quand même la réponse brute.
- Le planning (heures, durées) est calculé dans le workflow en Python ; la page ne fait qu'afficher.
- La page n'affiche que les jeux renvoyés par le workflow (aucune invention côté site).
- Délai max d'attente : 180 s (les appels LLM sont lents).
