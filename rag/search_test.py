"""Teste search_games avec une vraie requête, comme le fera n8n.

    python search_test.py "cooperative fantasy adventure with card play" --players 3 --max-duration 120
"""
import argparse
import json
import os

import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("query", help="rag_query_en (anglais, sans chiffres)")
ap.add_argument("--players", type=int)
ap.add_argument("--max-duration", type=int)
ap.add_argument("--complexities", help="ex. facile,moyen")
ap.add_argument("--themes", default="", help="ex. heroic_fantasy,horreur")
ap.add_argument("--limit", type=int, default=10)
args = ap.parse_args()

from openai import OpenAI
vec = OpenAI().embeddings.create(model="text-embedding-3-small", input=args.query).data[0].embedding

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    rows = conn.execute(
        # Pas de pourcent dans les commentaires SQL ci-dessous : psycopg les prendrait pour des marqueurs.
        """-- Colonnes à afficher parmi celles que renvoie search_games.
           -- similarity::numeric convertit le float en nombre décimal, round(..., 3) garde 3 décimales.
           select name, min_players, max_players, max_duration_min, complexity, mode,
                  themes, round(similarity::numeric, 3), theme_matches
           -- On lit la fonction comme une table. « nom => valeur » passe un paramètre par son nom (kwargs) ;
           -- chaque marqueur est rempli par psycopg avec la liste de valeurs donnée après la requête.
           -- ::vector convertit le texte JSON du vecteur au type pgvector.
           from search_games(query_embedding => %s::vector, p_players => %s, p_max_duration => %s,
                             p_complexities => %s, p_themes => %s, p_limit => %s)""",
        [json.dumps(vec), args.players, args.max_duration,
         args.complexities.split(",") if args.complexities else None,
         [t for t in args.themes.split(",") if t], args.limit]).fetchall()
for r in rows:
    print(r)
