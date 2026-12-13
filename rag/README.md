# RAG des jeux (Supabase / pgvector)

Scripts d'alimentation de la base des jeux (31 918 jeux BGG classés), lancés à la main.
Ils ne font pas partie du site Django : le site lit seulement la base, avec le rôle `site_reader`.
Installation complète pas à pas (Windows, Linux, macOS) et mise à jour : voir `../INSTALLATION.md`, étape 3
et « Mettre à jour une installation existante ».


## Installation (dépendances séparées du site)
```bash
cd rag
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell) : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Les clés (`OPENAI_API_KEY`, `DATABASE_URL`, `BGG_API_TOKEN`) se passent en variables d'environnement,
jamais dans le dépôt. Les données (`bgg_data/`, `*.jsonl`, `games_export.csv.gz`, CSV BGG) sont ignorées par git.

## Contenu
- `bgg/bgg_fetch.py` : récupération des fiches BGG depuis le CSV de classement (voir `bgg/README.md`), produit `bgg_games.jsonl`.
- `prepare_games.py` : fiches BGG (sortie de bgg_fetch.py) -> une ligne par jeu, colonnes de filtre + `embedding_text`.
- `schema.sql` : table `games`, table `vocabulary` (valeurs autorisées en anglais + libellés français + ordre des niveaux),
  fonctions `search_games` (filtres stricts puis similarité) et `find_games_by_name` (autocomplétion, jeux cités).
  Relançable sans perte de données (`if not exists`, fonctions recréées).
- `create_site_reader.sql` : rôle en lecture seule du site (remplacer le mot de passe avant de lancer).
- `migrate_values_en.sql` : migration ponctuelle des valeurs de classification en anglais (base déjà chargée).
- `maj_search_games_vocabulary.sql` : mise à jour de `search_games` (ordre des niveaux lu dans `vocabulary`)
  sur une base créée avant le 9 déc.
- `load_games.py`, `search_test.py`, `export_games.py`, `import_games.py` : voir ci-dessous.

## Chargement (depuis `rag/`)
0. `python bgg/bgg_fetch.py fetch --csv boardgames_ranks.csv` puis `python bgg/bgg_fetch.py merge --out bgg_games.jsonl`
1. `python prepare_games.py bgg_games.jsonl --ranked-only > games_ready.jsonl`
2. `python load_games.py games_ready.jsonl --limit 50` puis sans `--limit` : embeddings (text-embedding-3-small,
   1536 dimensions, par lots de 100) et upsert sur `bgg_id`. Reprise automatique : les jeux déjà chargés sont sautés.
3. `python search_test.py "cooperative fantasy adventure" --players 3 --max-duration 120` pour tester.

Variables : `OPENAI_API_KEY`, `DATABASE_URL` (chaîne « Session pooler » du bouton Connect de Supabase).

## Requête (n8n)
1. Embedding de `rag_query_en` (JSON du bloc 3, en anglais) avec le même modèle et les mêmes dimensions.
2. `select * from search_games(query_embedding => ..., p_players => 4, p_max_duration => 90, ...)`
   via le nœud Postgres ou `POST /rest/v1/rpc/search_games`.
3. Le workflow ne garde que les `bgg_id` renvoyés (et les jeux cités, retrouvés par `find_games_by_name`) ;
   les notes et le classement sont calculés en Python, l'IA ne choisit aucun jeu.

Modèle d'embedding : `openai/text-embedding-3-small` (1536 dimensions) via le proxy LiteLLM de Jedha dans n8n.
Valeurs de classification (anglais) : table `vocabulary`, seule source pour le site et le workflow.

## Partager la base avec l'équipe
- `python export_games.py` -> `games_export.csv.gz` (données + embeddings).
- Chacun suit `IMPORT.md` avec `import_games.py` pour reconstruire la base dans son Supabase.
