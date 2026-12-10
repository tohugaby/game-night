"""Exporte la table games (données + embeddings) dans un fichier CSV compressé.

    export DATABASE_URL="postgresql://postgres.<ref>:<mdp>@aws-0-<region>.pooler.supabase.com:5432/postgres"
    python export_games.py                       # -> games_export.csv.gz
    python export_games.py --out autre_nom.csv.gz

À partager avec schema.sql et import_games.py : voir IMPORT.md.
"""
import argparse
import gzip
import os

import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="games_export.csv.gz")
args = ap.parse_args()

with psycopg.connect(os.environ["DATABASE_URL"]) as conn, gzip.open(args.out, "wb", compresslevel=6) as f:
    conn.execute("set statement_timeout = 0")  # SQL : pas de durée max pour les requêtes de cette connexion (0 = illimité)
    # SQL : count(*) compte toutes les lignes, count(embedding) seulement celles où embedding n'est pas null.
    n = conn.execute("select count(*), count(embedding) from games").fetchone()
    print(f"{n[0]} jeux dont {n[1]} avec embedding : export en cours…")
    # SQL : « copy (requête) to stdout » envoie le résultat en flux au client (bien plus rapide qu'un select
    # ligne par ligne) ; format csv avec une ligne d'en-tête ; order by bgg_id = trié par identifiant.
    with conn.cursor().copy("copy (select * from games order by bgg_id) to stdout (format csv, header)") as copy:
        for data in copy:
            f.write(data)
print(f"Terminé : {args.out} ({os.path.getsize(args.out) / 1e6:.0f} Mo)")
