# Reconstruire la base des jeux dans son Supabase

Deux façons de faire :
- **A. Avec les embeddings** (`games_export.csv.gz`, environ 280 Mo) : copie exacte, pas de clé OpenAI pour l'import.
- **B. Sans les embeddings** (`games_ready.jsonl`, fichier bien plus léger) : chacun recalcule les embeddings
  avec sa clé OpenAI (environ 0,17 $ pour 31 918 jeux) via `load_games.py`. Voir en bas.

## A. Import de l'export complet

Fichiers nécessaires (même dossier) : `games_export.csv.gz` (partagé hors dépôt, à poser dans `rag/`), `schema.sql`, `import_games.py`.

1. Créer un projet Supabase (offre gratuite). Retenir le mot de passe de la base.
2. Récupérer la chaîne de connexion : bouton **Connect** > Connection string > **Session pooler**.
   Remplacer `[YOUR-PASSWORD]` par le mot de passe de la base (pas une clé API).
3. Installer et lancer :
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   python -m pip install "psycopg[binary]"
   export DATABASE_URL="postgresql://postgres.<ref>:<mot_de_passe>@aws-0-<région>.pooler.supabase.com:5432/postgres"
   python import_games.py
   ```
4. Vérifier dans l'éditeur SQL : `select count(*), count(embedding) from games;`

Notes
- Le script crée la table, les index, les fonctions `search_games` / `find_games_by_name` et active le RLS.
- Comptez quelques minutes d'import et environ 300 Mo d'espace (limite gratuite : 500 Mo).
- Pour recharger une base déjà remplie : `python import_games.py --replace`.
- Pas besoin de clé OpenAI pour l'import : les embeddings sont dans le fichier. Il en faut une pour
  calculer l'embedding des requêtes (même modèle : text-embedding-3-small, 1536 dimensions).

## B. Recalcul des embeddings
Fichiers : `games_ready.jsonl`, `schema.sql`, `load_games.py`.
1. Lancer `schema.sql` dans l'éditeur SQL de Supabase.
2. `python -m pip install openai "psycopg[binary]"`, puis définir `OPENAI_API_KEY` et `DATABASE_URL`.
3. `python load_games.py games_ready.jsonl` (reprise possible si coupure).
