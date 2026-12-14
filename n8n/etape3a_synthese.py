# Mode : Run Once for All Items. Entrée : un élément par joueur (profil fusionné du nœud 2b).
# Sortie : UN seul élément, la synthèse du groupe (paramètres de search_games + infos pour le score IA).
# Aucun import : l'instance Jedha interdit tous les modules (même collections, datetime).

# 1. Lecture des joueurs ; la soirée (party) est recopiée dans chaque joueur par le nœud 2b
players = [dict(it["json"]) for it in _items]
party = players[0].get("party") or {}
vocab = players[0].get("vocab") or {}            # table vocabulary, triée par sort_order (du plus bas au plus haut)
for p in players:
    p.pop("party", None)
    p.pop("vocab", None)

# Niveaux ordonnés, lus dans la base (plus rien en dur)
LEVELS = {"complexity": vocab.get("complexity", []), "luck": vocab.get("luck", [])}

# 2. Durée de la soirée en minutes (gère le passage de minuit : 21:00 -> 01:00 = 240)
def to_minutes(hhmm):
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)

def evening_minutes(start, end):
    duration = to_minutes(end) - to_minutes(start)
    if duration <= 0:
        duration += 24 * 60          # la soirée passe minuit
    return duration

total_min = None
if party.get("start_time") and party.get("end_time"):
    total_min = evening_minutes(party["start_time"], party["end_time"])

# 3. Filtres stricts : la contrainte la plus restrictive gagne
limits = [p["max_game_duration_min"] for p in players if p.get("max_game_duration_min")]
if total_min:
    limits.append(total_min)                     # une partie ne peut pas dépasser la soirée
max_game_min = min(limits) if limits else None

ages = [p["age"] for p in players if isinstance(p.get("age"), int)]
min_age = min(ages) if ages else None             # âge du plus jeune joueur

def ceiling(field):
    """Niveau le plus bas demandé par au moins un joueur (None si personne n'a rien dit)."""
    asked = [p[field] for p in players if p.get(field) in LEVELS[field]]
    return min(asked, key=LEVELS[field].index) if asked else None

max_complexity = ceiling("complexity")
complexities = LEVELS["complexity"][: LEVELS["complexity"].index(max_complexity) + 1] if max_complexity else None
max_luck = ceiling("luck")

avoid = [g for p in players for g in p.get("games_to_avoid", [])]
exclude_ids = sorted({g["bgg_id"] for g in avoid if g.get("bgg_id")})

# 4. Préférences (tri et score IA, jamais des filtres)
def count(values):
    """Compte les occurrences, triées de la plus fréquente à la moins fréquente."""
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))

mode_counts = count(p.get("preferred_mode") or "indifferent" for p in players)
theme_counts = count(t for p in players for t in p.get("preferred_themes", []))
types = sorted({t for p in players for t in p.get("preferred_types", [])})

def group_games(key):
    """Jeux cités par le groupe, sans doublon, avec les joueurs qui les ont cités."""
    found = {}
    for p in players:
        for g in p.get(key, []):
            k = g.get("bgg_id") or g["name"].lower()
            entry = found.setdefault(k, {"bgg_id": g.get("bgg_id"), "name": g["name"], "players": []})
            entry["players"].append(p["nickname"])
    return list(found.values())

# 5. Texte de la recherche vectorielle : les envies en anglais, sans doublon
wishes = list(dict.fromkeys(p["wishes_en"] for p in players if p.get("wishes_en")))
rag_query_en = "; ".join(wishes) if wishes else "fun board game for a game night"

return [{"json": {
    "party": party,
    "player_count": len(players),
    "total_duration_min": total_min,
    "hard_filters": {                 # noms = paramètres de search_games
        "p_players": len(players),
        "p_max_duration": max_game_min,
        "p_min_age": min_age,
        "p_complexities": complexities,
        "p_max_luck": max_luck,
        "p_exclude_ids": exclude_ids,
    },
    "group_preferences": {
        "themes": [{"theme": t, "players_interested": n} for t, n in theme_counts.items()],
        "mode": mode_counts,
        "types": types,
    },
    "p_themes": list(theme_counts),
    "rag_query_en": rag_query_en,
    "owned_games": group_games("owned_games"),
    "games_to_replay": group_games("games_to_replay"),
    "games_to_try": group_games("games_to_try"),
    "games_to_avoid": group_games("games_to_avoid"),
    "players": players,
}}]
