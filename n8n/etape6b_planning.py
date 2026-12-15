# Nœud « 6b. Planning de la soirée » (Code, Python natif, Run Once for All Items)
# But : construire 3 propositions de soirée (jeux + horaires) à partir des jeux classés par 6a,
#       et préparer les messages pour les jeux cités refusés (rejected_requests).
# Aucun import (instance Jedha). Entrée : UN élément, le dossier classé par 6a.
# Sortie : le format attendu par le site (README : proposals, rejected_requests).

dossier = dict(_items[0]["json"])
games = dossier["candidates"]                      # déjà triés du meilleur au moins bon (6a)
players = dossier["players"]
total_min = dossier["total_duration_min"]          # durée de la soirée en minutes (calculée au nœud 3a)

# --- Réglages (modifiables en un seul endroit) ---
DEFAULT_GAME_MIN = 30        # durée retenue quand BGG ne donne pas de durée (0)
RULES_NEW_MIN = 10           # explication des règles d'un jeu que personne n'a cité
RULES_KNOWN_MIN = 5          # explication rapide si un joueur possède ou connaît le jeu
TRANSITION_MIN = 5           # ranger un jeu, sortir le suivant
PAUSE_MIN = 15               # pause au milieu des soirées longues
PAUSE_IF_LONGER_THAN = 150   # pas de pause pour une soirée courte
SATISFIED_FROM = 7           # un joueur est « content » d'un jeu à partir de cette note


# 1. Heures : « 21:00 » <-> minutes depuis minuit
def to_minutes(hhmm):
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)

def to_hhmm(total):
    total = total % (24 * 60)                       # après minuit : 24:30 -> 00:30
    return str(total // 60).zfill(2) + ":" + str(total % 60).zfill(2)

start = to_minutes(dossier.get("start_time") or "20:00")


# 2. Durées d'un jeu
def play_min(game):
    """Durée d'une partie : la durée max BGG, sinon la min, sinon la valeur par défaut."""
    return game.get("max_duration_min") or game.get("min_duration_min") or DEFAULT_GAME_MIN

def rules_min(game):
    return RULES_KNOWN_MIN if game["cited_by"] else RULES_NEW_MIN

def slot_min(game):
    return rules_min(game) + play_min(game) + TRANSITION_MIN

budget = total_min - (PAUSE_MIN if total_min > PAUSE_IF_LONGER_THAN else 0)


# 3. Remplir une soirée : on prend les jeux dans l'ordre donné tant qu'il reste du temps
def fill(ordered_games, already=None):
    chosen = list(already or [])
    used = sum(slot_min(game) for game in chosen)
    for game in ordered_games:
        if game in chosen:
            continue
        if used + slot_min(game) <= budget:
            chosen.append(game)
            used += slot_min(game)
    return chosen


# 4. Les 3 propositions
# 4a. Le meilleur pour le groupe : ordre du classement
best_for_group = fill(games)

# 4b. Chacun son coup de cœur : chaque joueur reçoit d'abord son jeu préféré (pas encore choisi)
favorites = []
for player in players:
    nickname = player["nickname"]
    ranked_for_player = sorted(games, key=lambda game: -game["player_scores"][nickname])  # tri stable : à égalité, ordre du groupe
    for game in ranked_for_player:
        if game not in favorites:
            favorites.append(game)
            break
favorites_evening = fill(games, fill(favorites))

# 4c. Avec les jeux de la table : d'abord les jeux possédés par un joueur (disponibles ce soir)
owned = [game for game in games if any(cite["list"] == "owned_games" for cite in game["cited_by"])]
owned_evening = fill(games, fill(owned))


# 5. Horaires : le jeu le plus court en premier (échauffement), puis l'ordre choisi ; pause au milieu
def schedule(chosen):
    if not chosen:
        return []
    warm_up = min(chosen, key=play_min)
    ordered = [warm_up] + [game for game in chosen if game is not warm_up]
    lines = []
    clock = start
    pause_done = total_min <= PAUSE_IF_LONGER_THAN
    for game in ordered:
        if not pause_done and clock - start >= total_min / 2:
            lines.append({"start": to_hhmm(clock), "end": to_hhmm(clock + PAUSE_MIN), "label": "Pause"})
            clock += PAUSE_MIN
            pause_done = True
        lines.append({"start": to_hhmm(clock), "end": to_hhmm(clock + rules_min(game)),
                      "label": "Explication des règles : " + game["name"]})
        clock += rules_min(game)
        lines.append({"start": to_hhmm(clock), "end": to_hhmm(clock + play_min(game)),
                      "label": "Partie de " + game["name"]})
        clock += play_min(game) + TRANSITION_MIN
    return lines

def game_card(game):
    return {
        "bgg_id": game["bgg_id"],
        "name": game["name"],
        "duration_min": play_min(game),
        "duration_estimated": not (game.get("max_duration_min") or game.get("min_duration_min")),
        "rules_explanation_min": rules_min(game),
        "group_score": game["group_score"],
        "player_scores": {player["nickname"]: game["player_scores"][player["nickname"]] for player in players},  # note de chaque joueur (0 à 10), ordre des joueurs
        "players_satisfied": [name for name, score in game["player_scores"].items() if score >= SATISFIED_FROM],
        "owned_by": [cite["player"] for cite in game["cited_by"] if cite["list"] == "owned_games"],
        "bgg_url": "https://boardgamegeek.com/boardgame/" + str(game["bgg_id"]),
        "buy_url": None,
    }

def proposal(rank, title, chosen):
    happy = {name for game in chosen for name, score in game["player_scores"].items() if score >= SATISFIED_FROM}
    return {
        "rank": rank,
        "title": title,
        "reason": None,                              # phrase écrite par le nœud « explications » (IA)
        "players_without_favorite": [p["nickname"] for p in players if p["nickname"] not in happy],
        "games": [game_card(game) for game in chosen],
        "schedule": schedule(chosen),
    }

options = [("Le meilleur pour tout le groupe", best_for_group), ("Chacun son coup de cœur", favorites_evening)]
if owned:                                            # seulement si un joueur a apporté un jeu
    options.append(("Avec les jeux de la table", owned_evening))
# Plan B : la même méthode, mais sans les jeux de la proposition 1 (utile quand les propositions se ressemblent)
options.append(("Plan B : d'autres jeux", fill([game for game in games if game not in best_for_group])))

proposals = []
seen = []                                            # listes de bgg_id déjà proposées
for title, chosen in options:
    ids = sorted(game["bgg_id"] for game in chosen)
    if not chosen or ids in seen:                    # proposition vide ou identique à une précédente : on la saute
        continue
    seen.append(ids)
    proposals.append(proposal(len(proposals) + 1, title, chosen))
    if len(proposals) == 3:                          # 3 propositions au maximum
        break


# 5b. Aucune proposition : un message qui dit quoi assouplir (affiché par le site à la place des propositions)
message = None
if not proposals:
    if not games:
        message = ("Aucun jeu ne respecte tous les critères du groupe. "
                   "Assouplissez un critère (durée, complexité, hasard) puis relancez.")
    else:
        shortest = min(games, key=slot_min)
        message = ("Les jeux trouvés sont trop longs pour cette soirée : le plus court, " + shortest["name"]
                   + ", demande " + str(slot_min(shortest)) + " min avec l'explication des règles, pour "
                   + str(max(budget, 0)) + " min de jeu disponibles. "
                   "Allongez la soirée ou assouplissez un critère (durée, complexité), puis relancez.")


# 6. Jeux cités refusés : un message en français par joueur
REASONS_FR = {
    "players": "il ne se joue pas bien à " + str(len(players)) + " joueurs",
    "duration": "une partie est trop longue pour ce soir",
    "age": "il n'est pas adapté à l'âge du plus jeune joueur",
    "complexity": "il est plus complexe que le niveau demandé",
    "luck": "il a plus de hasard que le niveau demandé",
    "avoided": "un joueur a demandé à l'éviter",
}
rejected_requests = []
for game in dossier.get("rejected_cited", []):
    why = ", ".join(REASONS_FR.get(code, code) for code in game["blocked_by"])
    for nickname in sorted({cite["player"] for cite in game["cited_by"]}):
        rejected_requests.append({"nickname": nickname, "message": "Pas de " + game["name"] + " ce soir : " + why + "."})
for game in dossier.get("unknown_cited", []):
    for nickname in game["players"]:
        rejected_requests.append({"nickname": nickname,
                                  "message": game["name"] + " est introuvable dans notre base de jeux : il n'a pas pu être proposé."})

return [{"json": {
    "party_id": dossier["party_id"],
    "status": "ok",
    "proposals": proposals,
    "message": message,                              # None quand il y a au moins une proposition
    "rejected_requests": rejected_requests,
    "duplicates_removed": dossier.get("duplicates_removed", []),
    "ai_check": dossier.get("ai_check"),
    "organizer_note": dossier.get("organizer_note"),
}}]
