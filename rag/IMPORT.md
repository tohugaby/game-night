# Reconstruire la base des jeux dans son Supabase

> Guide pas à pas avec les commandes Windows, Linux et macOS : `../INSTALLATION.md`, étape 3.
> Recharger une base existante : `../INSTALLATION.md`, « Mettre à jour une installation existante ».

Deux façons de faire :
- **A. Avec les embeddings** (`games_export.csv.gz`, environ 280 Mo) : copie exacte, pas de clé OpenAI pour l'import.
- **B. Sans les embeddings** (`games_ready.jsonl`, fichier bien plus léger) : chacun recalcule les embeddings
  avec sa clé OpenAI (environ 0,17 $ pour 31 918 jeux) via `load_games.py`. Voir en bas.

## A. Import de l'export complet

Fichiers nécessaires (même dossier) : `games_export.csv.gz` (partagé hors dépôt, à poser dans `rag/`), `schema.sql`, `import_games.py`.

1. Créer un projet Supabase (offre gratuite). Retenir le mot de passe de la base.
2. Récupérer la chaîne de connexion : bouton **Connect** > Connection string > **Session pooler**.
   Remplacer `[YOUR-PASSWORD]` par le mot de passe de la base (pas une clé API).
3. Installer et lancer (Mac / Linux ; Windows : voir `INSTALLATION.md`) :
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   python -m pip install -r requirements.txt
   export DATABASE_URL="postgresql://postgres.<ref>:<mot_de_passe>@aws-0-<région>.pooler.supabase.com:5432/postgres"
   python import_games.py
   unset DATABASE_URL   # cette adresse a tous les droits : ne pas la laisser au site
   ```
4. Vérifier dans l'éditeur SQL : `select count(*), count(embedding) from games;`

Notes
- Le script exécute `schema.sql` : tables `games` et `vocabulary`, index, fonctions `search_games` / `find_games_by_name`, RLS.
- Ensuite : `create_site_reader.sql` (compte lecture seule du site), à relancer aussi après un `--replace`.
- Comptez quelques minutes d'import et environ 300 Mo d'espace (limite gratuite : 500 Mo).
- Pour recharger une base déjà remplie : `python import_games.py --replace`.
- Pas besoin de clé OpenAI pour l'import : les embeddings sont dans le fichier. Il en faut une pour
  calculer l'embedding des requêtes (même modèle : text-embedding-3-small, 1536 dimensions).

## B. Recalcul des embeddings
Fichiers : `games_ready.jsonl`, `schema.sql`, `load_games.py`.
1. Lancer `schema.sql` dans l'éditeur SQL de Supabase.
2. `python -m pip install -r requirements.txt`, puis définir `OPENAI_API_KEY` et `DATABASE_URL`.
3. `python load_games.py games_ready.jsonl` (reprise possible si coupure).
