# Workflow n8n principal : code des nœuds

Copies de référence du code collé dans les nœuds du workflow (l'export JSON du workflow est partagé à part).

| Fichier | Nœud | Rôle |
|---|---|---|
| `etape3_prompt_extraction.txt` | 3. Texte -> Profil IA (OpenAI, message System en mode Expression) | L'IA extrait seulement le texte libre, avec les valeurs autorisées lues dans `vocabulary` |
| `etape4_fusion.js` | 4. Fusion Profil Joueur (Code JS, Run Once for Each Item) | Règles de fusion formulaire + texte validées sur Discord le 8 déc. |
| `etape5_synthese.py` | 5. Synthèse Critères Soirée (Code Python natif, Run Once for All Items) | Filtres stricts pour `search_games`, préférences, `rag_query_en` |
| `donnees_test_webhook.json` | 1. Webhook (données épinglées) | Vraie requête envoyée par le site |

Chaîne : Webhook (`game-night`) → Split Out + Vocabulaire (Postgres) → Merge → IA → Fusion → Synthèse → (à venir) embedding, `search_games`, score IA, planning Python, Respond to Webhook.

Règle : JavaScript pour la plomberie n8n (lire un autre nœud, apparier), Python pour la logique métier.
Python de l'instance Jedha : natif, **aucun import autorisé** (même `datetime`, `collections`).
