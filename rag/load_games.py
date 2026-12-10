"""Calcule les embeddings et charge les jeux préparés dans Supabase (upsert sur bgg_id).

Entrée : games_ready.jsonl produit par prepare_games.py.
Reprise : les jeux qui ont déjà un embedding sont sautés (sauf --force).

    pip install openai "psycopg[binary]"
    export OPENAI_API_KEY=...
    export DATABASE_URL="postgresql://postgres.<ref>:<mdp>@aws-0-<region>.pooler.supabase.com:5432/postgres"
    python load_games.py games_ready.jsonl --limit 50     # premier essai
    python load_games.py games_ready.jsonl                # tout
    python load_games.py games_ready.jsonl --metadata-only   # après changement des règles de classement
"""
import argparse
import json
import os
import sys
import time

import psycopg

MODEL = "text-embedding-3-small"  # 1536 dimensions par défaut : ne pas passer `dimensions`
BATCH = 100                        # ~500 tokens par jeu -> ~50 000 tokens par appel

COLUMNS = [
    "bgg_id", "name", "alternate_names", "year_published", "min_players", "max_players",
    "best_players", "recommended_players", "min_duration_min", "max_duration_min", "min_age",
    "language_dependence", "bgg_weight", "complexity", "mode", "solo", "deck_building", "types",
    "luck", "ai_review_fields", "themes", "bgg_rating", "bgg_bayes_rating", "bgg_rank",
    "users_rated", "categories", "mechanics", "description", "thumbnail", "fetched_at",
]
# Insère un jeu, ou le met à jour s'il existe déjà (« upsert », comme update_or_create en Django).
# Les commentaires SQL (--) ci-dessous partent avec la requête ; ils ne contiennent ni pourcent ni accolades
# (psycopg et la f-string les interpréteraient).
UPSERT = f"""
-- Colonnes remplies : celles de COLUMNS, puis le vecteur, le nom du modèle et la date de mise à jour.
insert into games ({", ".join(COLUMNS)}, embedding, embedding_model, updated_at)
-- Un marqueur par valeur, rempli par psycopg ; ::vector convertit le texte JSON "[0.1, ...]" en vecteur pgvector.
values ({", ".join("%s" for _ in COLUMNS)}, %s::vector, %s, now())
-- Si ce bgg_id existe déjà : on remplace chaque colonne par la nouvelle valeur
-- (« excluded » = la ligne qu'on essayait d'insérer).
on conflict (bgg_id) do update set
  {", ".join(f"{c} = excluded.{c}" for c in COLUMNS if c != "bgg_id")},
  embedding = excluded.embedding, embedding_model = excluded.embedding_model, updated_at = now()
"""


# Met à jour les colonnes descriptives d'un jeu sans toucher à son vecteur (option --metadata-only).
UPDATE_META = f"""
-- « colonne = marqueur » pour chaque colonne sauf bgg_id, puis la date de mise à jour.
update games set {", ".join(f"{c} = %s" for c in COLUMNS if c != "bgg_id")}, updated_at = now()
-- Seulement la ligne de ce jeu (sans where, toutes les lignes seraient modifiées).
where bgg_id = %s
"""


def openai_embedder():
    from openai import OpenAI
    client = OpenAI()

    def embed(texts):
        for attempt in range(6):
            try:
                resp = client.embeddings.create(model=MODEL, input=texts)
                return [d.embedding for d in resp.data], resp.usage.total_tokens
            except Exception as exc:  # 429 / 5xx / réseau
                wait = 2 ** attempt
                print(f"  erreur embeddings ({exc.__class__.__name__}), nouvel essai dans {wait} s", file=sys.stderr)
                time.sleep(wait)
        raise RuntimeError("embeddings impossibles après 6 essais")
    return embed


def main(embed=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--limit", type=int, help="nombre max de jeux à charger (essai)")
    ap.add_argument("--force", action="store_true", help="recalcule aussi les jeux déjà chargés")
    ap.add_argument("--metadata-only", action="store_true",
                    help="met à jour les colonnes (classification, âge...) sans recalculer les embeddings")
    args = ap.parse_args()

    games = [json.loads(line) for line in open(args.jsonl, encoding="utf-8") if line.strip()]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        if args.metadata_only:  # le texte embeddé ne dépend pas de la classification : pas de coût OpenAI
            with conn.cursor() as cur:
                cur.executemany(UPDATE_META, [[g.get(c) for c in COLUMNS if c != "bgg_id"] + [g["bgg_id"]]
                                              for g in games])
            conn.commit()
            print(f"{len(games)} fiches mises à jour (sans embedding)")
            return
        embed = embed or openai_embedder()
        # SQL : identifiants des jeux qui ont déjà un vecteur (is not null = « n'est pas None »).
        done = set() if args.force else {
            r[0] for r in conn.execute("select bgg_id from games where embedding is not null")}
        todo = [g for g in games if g["bgg_id"] not in done][: args.limit]
        print(f"{len(games)} jeux lus, {len(done)} déjà chargés, {len(todo)} à traiter")

        tokens = 0
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            vectors, used = embed([g["embedding_text"] for g in chunk])
            tokens += used
            with conn.cursor() as cur:
                cur.executemany(UPSERT, [
                    [g.get(c) for c in COLUMNS] + [json.dumps(v), f"{MODEL}@{len(v)}"]
                    for g, v in zip(chunk, vectors)])
            conn.commit()  # un lot validé = reprise possible sans rien perdre
            print(f"  {i + len(chunk)}/{len(todo)} jeux chargés ({tokens} tokens, ~{tokens * 0.02 / 1e6:.3f} $)")


if __name__ == "__main__":
    main()
