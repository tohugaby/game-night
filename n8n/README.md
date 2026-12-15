# Workflow n8n principal : code des nœuds

Copies de référence du code collé dans les nœuds du workflow, et export complet du workflow (`workflow_game_night.json`, à importer dans n8n : menu ⋯ → Import from File ; il faut ensuite choisir ses propres credentials Postgres, OpenAI (proxy LiteLLM Jedha) et Header Auth du webhook `X-Webhook-Token`). Pas à pas : `../INSTALLATION.md`, étape 6 ; recréer le compte n8n de Tom à l'identique (credentials, réglages) : `RECREER_N8N.md` ; nouvelle version du workflow : « Mettre à jour une installation existante », partie 2.

Après une modification dans n8n : réexporter (⋯ → Download), remplacer `workflow_game_night.json`, et recopier ici le code des nœuds modifiés (les fichiers ci-dessous doivent rester identiques au contenu des nœuds). L'export contient des notes (Sticky Notes) qui expliquent chaque étape ; leurs textes sont aussi dans `notes_workflow.md`.

## Chaîne des nœuds

| Nœud | Type | Fichier | Rôle |
|---|---|---|---|
| 1a. Réception de la soirée | Webhook POST `game-night`, Header Auth `X-Webhook-Token`, Respond = *Using 'Respond to Webhook' Node* | – | Reçoit la requête du site |
| 1b. Lecture du vocabulaire | Postgres (rôle `site_reader`) | – | Valeurs autorisées (table `vocabulary`) |
| 1c. Découpage par joueur + 1d. Ajout du vocabulaire | Split Out + Merge (All Possible Combinations) | – | Un élément par joueur, avec le vocabulaire |
| 2a. IA : profil depuis le texte | OpenAI, JSON Object | `etape2a_prompt_extraction.txt` | L'IA extrait seulement le texte libre |
| 2b. Fusion du profil joueur | Code JS, Each Item | `etape2b_fusion.js` | Règles de fusion formulaire + texte (Discord, 8 déc.) |
| 3a. Synthèse des critères | Code Python natif, All Items | `etape3a_synthese.py` | Filtres stricts, préférences, `rag_query_en` |
| 3b. Embedding des envies | HTTP POST `https://litellm.jedha.co/v1/embeddings` | – | Vecteur de `rag_query_en` (`openai/text-embedding-3-small`) |
| 3c. Recherche des jeux | Postgres, Always Output Data | `etape3c_search_games.sql` | `search_games` : filtres stricts + similarité |
| 3d. Jeux trouvés ? | If (`bgg_id` existe) | – | Vrai : suite normale (4a) ; faux : 3e |
| 3e. Réponse aucun jeu | Code JS, All Items | `etape3e_aucun_jeu.js` | Réponse sans proposition (`status: no_result`) + message avec les filtres à assouplir, envoyée par 8e puis enregistrée par 9a |
| 4a. Regroupement des candidats | Aggregate (champ `candidates`) | – | Un seul élément avec tous les candidats |
| 4b. Détails des jeux | Postgres | `etape4b_details_jeux.sql` | Catégories, mécaniques et `blocked_by` des candidats et des jeux cités |
| 4c. Préparation du dossier IA | Code JS, All Items | `etape4c_dossier_ia.js` | Candidats + jeux cités jouables, refusés, inconnus ; `bgg_tags` ; `has_notes` |
| 4d. Des notes à traduire ? | If (`has_notes` est vrai) | – | Vrai : 5a ; faux (aucune note organisateur ni joueur) : directement 5b, sans appel IA |
| 5a. IA : notes en tags | OpenAI, JSON Object, On Error = Continue | `etape5a_prompt_tags.txt` | Traduit les notes (organisateur, joueurs) en tags BGG |
| 5b. Contrôle anti-invention | Code JS, All Items | `etape5b_controle.js` | Jette les tags et pseudos inventés, les compte ; sans note, tags vides et `ai_check.ai_skipped` |
| 6a. Calcul des scores | Code Python natif, All Items | `etape6a_scores.py` | Doublons d'édition, grille de notation, classement (égalité : joueur le moins content, puis `similarity` de 3c ; note BGG en dernier recours) |
| 6b. Planning de la soirée | Code Python natif, All Items | `etape6b_planning.py` | Jusqu'à 3 propositions avec horaires, `rejected_requests` ; si aucune proposition, `message` (quoi assouplir) |
| 7a. Descriptions des jeux retenus | Postgres | `etape7a_descriptions.sql` | Descriptions BGG (documents du RAG) + mode, types, themes, thumbnail |
| 8a. IA : explications | OpenAI, JSON Object, On Error = Continue | `etape8a_prompt_explications.txt` | Phrases en français à partir des descriptions |
| 8b. Relevé des tokens | Code JS, All Items, On Error = Continue | `etape8b_releve_tokens.js` | Tokens de chaque appel IA (2a, 3b, 5a s'il a tourné, 8a) |
| 8c. Calcul du coût IA | Code Python natif, All Items, On Error = Continue | `etape8c_cout_ia.py` | Grille de prix OpenAI, coût par appel et total |
| 8d. Assemblage de la réponse | Code JS, All Items | `etape8d_reponse.js` | Format du site + `metrics` (dont `ai_cost`) |
| 8e. Réponse au site | Respond to Webhook (First Incoming Item) | – | Renvoie la réponse au site |
| 9a. Enregistrement de la soirée | Postgres, On Error = Continue | `etape9a_enregistrer_soiree.sql` | Une ligne par soirée dans `game_nights` |
| E. Réponse erreur au site | Respond to Webhook, JSON, Response Code 500 | – | Renvoie au site l'étape et le message d'erreur |

Nœuds IA (`openai/gpt-4o-mini`) et embedding : Retry On Fail (3 essais, 2 s d'attente).

Nœuds Postgres (1b, 3c, 4b, 7a, 9a) : Retry On Fail (Settings > Retry On Fail, Max Tries 3, Wait Between Tries 1000 ms). Une coupure passagère de Supabase (connexion refusée, délai dépassé) est retentée avant de passer par la sortie d'erreur. Coût au pire : environ 2 s d'attente par nœud, négligeable devant le délai de 180 s du site (`N8N_TIMEOUT_SECONDS`). Une erreur SQL (requête fausse) échoue aussi 3 fois, puis part vers « E. Réponse erreur au site ».

Température (Options > Sampling Temperature) : 0,2 pour 2a (profil) et 5a (tags) ; 0,5 pour 8a (explications), qui écrit des phrases. Essai à 0 le 14 déc. : aucun gain mesuré par l'évaluation E1 (voir `eval/README.md`), donc retour à 0,2.

Coût IA : « Simplify Output » est désactivé sur les nœuds OpenAI 2a, 5a et 8a pour que leur réponse contienne `usage` (le texte reste dans `output[0].content[0].text`). LiteLLM renvoie `cost: null`, d'où le calcul en Python dans 8c ; les prix sont en haut du code.

Gestion des erreurs : sur 1b, 2a, 2b, 3a, 3b, 3c, 3e, 4b, 4c, 5b, 6a, 6b, 7a et 8d, *On Error* = **Continue (using error output)**. Leur sortie « error » mène toutes au nœud « E. Réponse erreur au site ». Ce nœud répond en HTTP 500 avec `{"status": "error", "error": {"step": $prevNode.name, "message": ...}}`, et le site affiche tout de suite « Le workflow a échoué à l'étape « … » : … ». Pour 1b, 2a, 3b, 3c, 4b et 7a, la sortie d'erreur ne sert qu'une fois les 3 essais épuisés. 5a, 8a et 9a gardent *Continue* (regular output), car le workflow sait se passer d'eux.

Aucun jeu trouvé : sans résultat, 3c ne renverrait aucun élément et le workflow s'arrêterait sans répondre (pas d'erreur, donc pas de sortie « error »). D'où *Always Output Data* sur 3c (un élément vide), puis l'aiguillage 3d / 3e.
Des jeux trouvés mais aucun ne tient dans la soirée : 6b renvoie zéro proposition et un `message` (jeu le plus court, temps disponible), que 8d recopie avec `status: no_result`.
Credentials Postgres de l'export : `site_reader` pour « 1b », compte `postgres` pour 3c, 4b, 7a et 9a.
Notes du workflow (Sticky Notes 0 à ⑨) : textes dans `notes_workflow.md`.

## Base de données

- `etape9a_table_game_nights.sql` : création de la table `game_nights`, à exécuter une fois dans Supabase (relançable).
- `requetes_demo.sql` : requêtes commentées pour la démo (dernières soirées, inventions bloquées, jeux les plus proposés, demandes écartées, lien avec `site.organizer_partyrequest` par `party_id`).

## Règles

- JavaScript pour la plomberie n8n (lire un autre nœud, apparier), Python pour la logique métier (calculs, planning).
- Python de l'instance Jedha : natif, **aucun import autorisé** (même `datetime`, `collections`) ; il ne lit pas les autres nœuds, donc les données utiles voyagent dans les éléments.
- L'IA ne choisit ni ne note les jeux : elle extrait, traduit en tags et rédige. Chaque sortie de l'IA est contrôlée par du code (valeurs, tags et bgg_id connus seulement).
- Toute requête SQL est commentée en français ligne par ligne.
- Paramètres Postgres : un seul paramètre `$1`, un texte JSON (`{{ [ JSON.stringify({...}) ] }}`), car n8n coupe les paramètres aux virgules.

## Tests des nœuds Python

Les tests (`tests/`) exécutent le code des nœuds **tel quel**, hors de n8n : `tests/n8n_runner.py` lit le fichier `.py`, le place dans une fonction comme le fait n8n (le `return` final reste valide), fournit `_items` et refuse tout import, comme l'instance Jedha. Aucune modification du code collé dans n8n, aucune dépendance à installer (bibliothèque `unittest` de Python).

| Fichier de test | Ce qu'il vérifie |
|---|---|
| `test_code_des_noeuds.py` | Chaque `.py` est identique au nœud de `workflow_game_night.json` (qui fait foi), aucun import, tous les nœuds Python sont testés |
| `test_etape3a_synthese.py` | Durée de la soirée (passage de minuit), filtres stricts (durée, âge, complexité, hasard, exclusions), préférences, jeux cités, `rag_query_en` |
| `test_etape6a_scores.py` | Grille de notation (base 5, mode, thèmes, tags organisateur et perso, jeux cités, bornes 0-10), doublons d'édition, classement et départage |
| `test_etape6b_planning.py` | Remplissage du budget, pause, horaires (jeu court d'abord, minuit), durées par défaut, 3 propositions max sans doublon, messages des jeux refusés |

Depuis la racine du dépôt (environnement virtuel activé ou non) :

**🍎🐧 Mac / Linux**
```bash
python3 -m unittest discover -s n8n/tests -v
```

**🪟 Windows (PowerShell)**
```powershell
python -m unittest discover -s n8n\tests -v
```

Après une modification d'un nœud Python dans n8n : recopier le code dans le fichier `.py` et réexporter le workflow (sinon `test_fichiers_identiques_au_workflow` échoue), relancer les tests, puis adapter le test concerné si la règle métier a changé volontairement.

CI : GitHub Actions (`../.github/workflows/tests.yml`) lance ces tests et ceux du site à chaque push et à chaque pull request (onglet « Actions » du dépôt).
