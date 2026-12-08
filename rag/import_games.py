"""Reconstruit la table games dans son propre Supabase à partir de games_export.csv.gz.

    export DATABASE_URL="postgresql://postgres.<ref>:<mdp>@aws-0-<region>.pooler.supabase.com:5432/postgres"
    python import_games.py                       # crée le schéma puis charge les données
    python import_games.py --replace             # vide la table avant de recharger

Voir IMPORT.md.
"""
import argparse
import gzip
import os
import sys
from pathlib import Path

import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("--file", default="games_export.csv.gz")
ap.add_argument("--schema", default=str(Path(__file__).with_name("schema.sql")))
ap.add_argument("--replace", action="store_true", help="vide la table games avant l'import")
args = ap.parse_args()

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute("set statement_timeout = 0")
    conn.execute(Path(args.schema).read_text(encoding="utf-8"))  # table, index, fonctions, RLS
    if args.replace:
        conn.execute("truncate games")
    elif conn.execute("select exists (select 1 from games)").fetchone()[0]:
        sys.exit("La table games n'est pas vide : relance avec --replace pour la recharger.")

    with gzip.open(args.file, "rb") as f:
        header = f.readline().decode().strip()  # colonnes dans l'ordre du fichier
        with conn.cursor().copy(f"copy games ({header}) from stdin (format csv)") as copy:
            while data := f.read(1 << 20):
                copy.write(data)
    conn.commit()
    n = conn.execute("select count(*), count(embedding) from games").fetchone()
    print(f"Import terminé : {n[0]} jeux dont {n[1]} avec embedding.")
