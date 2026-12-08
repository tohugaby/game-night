"""Prépare les fiches BGG (sortie de bgg_fetch.py) pour Supabase/pgvector.

Une ligne = un jeu = un seul chunk. Sortie JSONL : colonnes de filtre strict + texte à embedder.
Usage : python prepare_games.py bgg_games.jsonl --ranked-only > games_ready.jsonl
        (ou bgg_data/batches/*.json ; --ranked-only = jeux classés BGG, ceux de la démo)

Valeurs stockées en anglais (décision du 8 déc.), libellés français côté site.
Les tables de correspondance (THEMES, seuils de complexité, hasard...) sont des propositions :
leurs valeurs sont à valider en équipe (même vocabulaire que le profil joueur).
"""
import json
import re
import sys

# --- Propositions à valider en équipe -------------------------------------------------
COMPLEXITY_THRESHOLDS = (2.0, 3.0)  # < 2 easy, 2 à 3 medium, > 3 hard

THEMES = {  # catégorie BGG -> thème (valeurs en anglais, libellés FR côté site ; à compléter)
    "Fantasy": "fantasy", "Mythology": "fantasy", "Adventure": "adventure",
    "Science Fiction": "science_fiction", "Space Exploration": "science_fiction",
    "Horror": "horror", "Zombies": "horror",
    "Economic": "economy", "Industry / Manufacturing": "economy",
    "Wargame": "war", "Modern Warfare": "war", "Civil War": "war",
    "Medieval": "historical", "Ancient": "historical", "Age of Reason": "historical",
    "Civilization": "civilization", "Animals": "nature", "Environmental": "nature",
    "Murder / Mystery": "mystery", "Deduction": "mystery",
    "Humor": "humor", "Party Game": "party",
}
COOP = {"Cooperative Game"}
MIXED = {"Team-Based Game", "Semi-Cooperative Game", "Traitor Game"}
DECK = {"Deck, Bag, and Pool Building", "Deck Construction"}
LUCK_HIGH = {"Dice Rolling", "Push Your Luck", "Roll / Spin and Move", "Chit-Pull System"}
LUCK_LOW = {"Open Drafting", "Worker Placement", "Action Points", "Perfect Information"}
FAMILY_TYPES = {  # classement BGG par famille -> type
    "strategygames": "strategy", "thematic": "thematic", "familygames": "family",
    "partygames": "party", "abstracts": "abstract", "wargames": "wargame",
    "childrensgames": "children", "cgs": "customizable_card_game",
}
DESC_MAX_CHARS = 1500  # ~350 tokens : la fin des descriptions BGG est souvent du détail de règles


def names(game, key):
    return [x["name"] for x in game.get("links", {}).get(key, [])]


def player_counts(game):
    """Nombres de joueurs « best » et « recommandés » d'après le vote BGG (Best+Reco > Not Reco)."""
    best, reco = [], []
    for r in game.get("polls", {}).get("suggested_numplayers", {}).get("results", []):
        n = r["numplayers"]
        if not n.isdigit():  # "4+" ignoré
            continue
        v = {o["value"]: o["votes"] for o in r["options"]}
        b, rec, no = v.get("Best", 0), v.get("Recommended", 0), v.get("Not Recommended", 0)
        if b + rec + no < 5:  # trop peu de votes : on se rabat sur min/max de la boîte
            continue
        if b + rec > no:
            reco.append(int(n))
            if b >= rec and b > no:
                best.append(int(n))
    return best, reco


def language_level(game):
    opts = (game.get("polls", {}).get("language_dependence", {}).get("results") or [{}])[0].get("options", [])
    if not opts or sum(o["votes"] for o in opts) < 3:
        return None
    return max(opts, key=lambda o: o["votes"])["level"]


def poll_age(game):
    """Âge médian voté par les joueurs BGG (repli quand la boîte n'indique pas d'âge)."""
    opts = (game.get("polls", {}).get("suggested_playerage", {}).get("results") or [{}])[0].get("options", [])
    votes = [(int(o["value"].split()[0]), o["votes"]) for o in opts if o["votes"]]
    total = sum(v for _, v in votes)
    if total < 3:
        return None
    acc = 0
    for age, v in sorted(votes):
        acc += v
        if acc * 2 >= total:
            return age


def complexity(weight):
    if not weight:
        return None
    lo, hi = COMPLEXITY_THRESHOLDS
    return "easy" if weight < lo else "medium" if weight <= hi else "hard"


def classify(game):
    cats, mechs = set(names(game, "categories")), set(names(game, "mechanics"))
    families = {r["name"] for r in game.get("stats", {}).get("ranks", []) if r["type"] == "family"}
    mode = "cooperative" if mechs & COOP else "mixed" if mechs & MIXED else "competitive"
    luck_score = len(mechs & LUCK_HIGH) - len(mechs & LUCK_LOW)
    luck = "high" if luck_score >= 2 else "medium" if luck_score >= 0 and mechs & LUCK_HIGH else "low"
    themes = sorted({THEMES[c] for c in cats if c in THEMES})[:3]
    # Décision (7 déc.) : règles Python d'abord, IA en complément sur les cas incertains.
    ai_fields = []
    if not themes:
        ai_fields.append("themes")
    if not (mechs & (LUCK_HIGH | LUCK_LOW)) or "Cooperative Game" in mechs:  # hasard non déductible
        ai_fields.append("luck")
    return {
        "ai_review_fields": ai_fields,
        "themes": sorted({THEMES[c] for c in cats if c in THEMES})[:3],
        "mode": mode,
        "solo": "Solo / Solitaire Game" in mechs,
        "deck_building": bool(mechs & DECK),
        "types": sorted({FAMILY_TYPES[f] for f in families if f in FAMILY_TYPES}),
        "luck": luck,
    }


def clean(text):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text[:DESC_MAX_CHARS].rsplit(" ", 1)[0] if len(text) > DESC_MAX_CHARS else text


def embedding_text(game, c):
    """Texte embeddé : ce qui décrit l'expérience de jeu. Pas de chiffres (gérés en SQL)."""
    parts = [
        game["name"],
        "Game types: " + ", ".join(c["types"]) if c["types"] else "",
        "Categories: " + ", ".join(names(game, "categories")),
        "Mechanics: " + ", ".join(names(game, "mechanics")),
        clean(game.get("description")),
    ]
    return "\n".join(p for p in parts if p)


def board_rank(game):
    for r in game.get("stats", {}).get("ranks", []):
        if r["name"] == "boardgame" and isinstance(r.get("rank"), int):
            return r["rank"]
    return None


def prepare(game):
    st = game.get("stats", {})
    best, reco = player_counts(game)
    c = classify(game)
    w = st.get("averageweight") or None
    return {
        "bgg_id": game["id"],
        "name": game["name"],
        "alternate_names": game.get("alternate_names") or [],  # titres FR utiles pour les jeux cités
        "year_published": game.get("year_published"),
        "min_players": game.get("min_players"),
        "max_players": game.get("max_players"),
        "best_players": best,
        "recommended_players": reco,
        "min_duration_min": game.get("min_playtime") or game.get("playing_time"),
        "max_duration_min": game.get("max_playtime") or game.get("playing_time"),
        "min_age": game.get("min_age") or poll_age(game),  # filtre strict ; null = jeu exclu si âge demandé
        "language_dependence": language_level(game),
        "bgg_weight": round(w, 2) if w else None,
        "complexity": complexity(w),
        "bgg_rating": st.get("average"),
        "bgg_bayes_rating": st.get("bayesaverage"),
        "bgg_rank": board_rank(game),
        "users_rated": st.get("usersrated"),
        "themes": c["themes"],
        "mode": c["mode"],
        "solo": c["solo"],
        "deck_building": c["deck_building"],
        "types": c["types"],
        "luck": c["luck"],
        "ai_review_fields": c["ai_review_fields"],  # champs à faire classer par l'IA (vide = rien)
        "categories": names(game, "categories"),
        "mechanics": names(game, "mechanics"),
        "description": clean(game.get("description")),  # affichage / contexte LLM
        "thumbnail": game.get("thumbnail"),
        "embedding_text": embedding_text(game, c),
        "fetched_at": game.get("fetched_at"),
    }


def read_games(path):
    with open(path, encoding="utf-8") as f:
        if path.endswith(".jsonl"):
            yield from (json.loads(line) for line in f if line.strip())
        else:
            yield from json.load(f)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Prépare les fiches BGG pour Supabase.")
    ap.add_argument("files", nargs="+", help="lots .json de bgg_fetch ou fichier .jsonl de merge")
    ap.add_argument("--ranked-only", action="store_true",
                    help="garder uniquement les jeux classés BGG (jeux de la démo)")
    args = ap.parse_args()
    seen = set()
    for p in args.files:
        for g in read_games(p):
            if g.get("type") != "boardgame" or g["id"] in seen:  # extensions et doublons exclus
                continue
            row = prepare(g)
            if args.ranked_only and row["bgg_rank"] is None:
                continue
            seen.add(g["id"])
            print(json.dumps(row, ensure_ascii=False))
        print(f"{p} : {len(seen)} jeux retenus au total", file=sys.stderr)
