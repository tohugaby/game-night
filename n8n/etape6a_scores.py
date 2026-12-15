# Nœud « 6a. Calcul des scores » (Code, Python natif, Run Once for All Items)
# But : retirer les doublons d'édition, appliquer la grille de notation à chaque jeu et chaque joueur, classer les jeux.
# Aucun import (instance Jedha). Entrée : UN élément, le dossier contrôlé par 5b.

dossier = dict(_items[0]["json"])
players = dossier["players"]
organizer_tags = [tag.lower() for tag in dossier.get("organizer_note_tags") or []]   # en minuscules : « Real-Time » = « Real-time »
personal_tags = {nickname: [tag.lower() for tag in tags]
                 for nickname, tags in (dossier.get("personal_note_tags") or {}).items()}

# 1. Doublons d'édition : même nom avant « : » ou « ( » = même jeu
#    ex. « Telestrations: 12 Player Party Pack » et « Telestrations » -> on n'en garde qu'un
def base_name(name):
    return name.split(":")[0].split("(")[0].strip().lower()

def keep_priority(game):                       # le plus petit gagne : cité d'abord, puis nom le plus court, puis meilleure note
    return (0 if game["cited_by"] else 1, len(game["name"]), -(game.get("bgg_rating") or 0))

families = {}                                  # nom de base -> jeux de la même famille
for game in dossier["candidates"]:
    families.setdefault(base_name(game["name"]), []).append(game)
unique_games = []
duplicates_removed = []
for games in families.values():
    games.sort(key=keep_priority)
    kept = games[0]
    unique_games.append(kept)
    for other in games[1:]:
        if other["cited_by"]:                  # un jeu cité n'est jamais retiré
            unique_games.append(other)
        else:
            duplicates_removed.append({"bgg_id": other["bgg_id"], "name": other["name"], "kept_bgg_id": kept["bgg_id"]})

# 2. La grille : on part de 5, on ajoute ou on retire, on borne entre 0 et 10
owned_ids = {game["bgg_id"] for game in unique_games
             if any(cite["list"] == "owned_games" for cite in game["cited_by"])}

def game_tags(game):
    return [tag.lower() for tag in (game.get("categories") or []) + (game.get("mechanics") or [])]

def matched(wanted_tags, tags):
    """Tags demandés trouvés dans le jeu. « drawing » trouve aussi « line drawing » (mot contenu dans le tag)."""
    return [wanted for wanted in wanted_tags if any(wanted in tag for tag in tags)]

def player_score(player, game):
    tags = game_tags(game)
    score = 5
    score += min(len(matched(organizer_tags, tags)), 2)                           # souhaits de l'organisateur trouvés dans le jeu : +1 chacun, au plus +2
    wanted = player.get("preferred_mode")
    if wanted and wanted == game.get("mode"):                             # mode identique
        score += 2
    elif wanted == "cooperative" and game.get("mode") == "mixed":         # jeu en équipes pour un amateur de coop
        score += 1
    elif wanted in ("cooperative", "competitive") and game.get("mode") in ("cooperative", "competitive") and wanted != game.get("mode"):
        score -= 1                                                        # modes opposés
    common_themes = [theme for theme in player.get("preferred_themes") or [] if theme in (game.get("themes") or [])]
    score += min(len(common_themes), 2)                                   # +1 par thème commun, au plus +2
    if matched(personal_tags.get(player["nickname"], []), tags):             # la note perso (traduite en tags par l'IA) colle au jeu
        score += 2
    if any(cite["player"] == player["nickname"] and cite["list"] in ("games_to_replay", "games_to_try")
           for cite in game["cited_by"]):
        score += 2
    if game["bgg_id"] in owned_ids:                                       # quelqu'un l'a ce soir
        score += 1
    return max(0, min(10, score))

# 3. Score de groupe = moyenne ; à égalité : le joueur le moins content, puis la similarité RAG
scored = []
for game in unique_games:
    scores = {player["nickname"]: player_score(player, game) for player in players}
    values = list(scores.values())
    scored.append(dict(game,
        player_scores=scores,
        group_score=round(sum(values) / len(values), 2),
        min_player_score=min(values),
        organizer_matches=matched(organizer_tags, game_tags(game)),       # pour expliquer la note pendant la démo
    ))

def closeness(game):
    """Similarité RAG (3c) : proximité entre la description du jeu et les envies du groupe (vecteurs, 0 à 1).
    Sert seulement à départager deux jeux de même note : le plus proche des envies passe devant, pas le plus connu.
    Un jeu cité hors recherche n'a pas de similarité : à égalité, il passe après les jeux trouvés par la recherche."""
    similarity = game.get("similarity")
    if similarity is None:
        return (1, 0)
    return (0, -similarity)

scored.sort(key=lambda game: (-game["group_score"], -game["min_player_score"], closeness(game),
                              -(game.get("bgg_rating") or 0)))     # note BGG : dernier recours (deux jeux cités sans similarité)

dossier["candidates"] = scored
dossier["duplicates_removed"] = duplicates_removed
return [{"json": dossier}]
