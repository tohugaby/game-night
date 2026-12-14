"""Fusion des annotations de l'équipe en une seule vérité terrain pour l'évaluation E1.

Chaque membre a rempli les 66 profils attendus à partir du même fichier pré-rempli
(annotations/<prénom>.json). Ce script :
1. ramène chaque valeur au vocabulaire de la table vocabulary (orthographes proches corrigées,
   valeurs hors liste retirées et signalées : l'IA ne peut pas les produire) ;
2. fusionne par vote majoritaire, champ par champ : une valeur unique est gardée si au moins
   2 annotateurs sur 3 la donnent, un élément de liste (type, thème, jeu) aussi ;
   si les 3 annotateurs donnent 3 valeurs différentes, la valeur de REFERENCE est gardée
   provisoirement et le cas est listé pour que l'équipe tranche ;
3. calcule l'accord entre annotateurs (plafond réaliste pour l'IA) ;
4. écrit attendus.json (fusionné) et fusion_rapport.md.

Convention « à rejouer OU à essayer » : un jeu cité par au moins 2 annotateurs (dans l'une ou
l'autre liste) est gardé ; s'il apparaît dans les deux listes chez au moins un annotateur, ou
dans des listes différentes selon les annotateurs, il est mis dans les deux listes, ce qui veut
dire « l'une ou l'autre est juste » pour evaluer_extraction.py.

Usage (depuis la racine du dépôt) :
    python eval/extraction/fusionner_annotations.py
"""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean

from evaluer_extraction import (ALL_FIELDS, DEFAULT_VOCAB, GAME_FIELDS, LIST_FIELDS, SINGLE_FIELDS,
                                compare_list, fully_correct, resolve_either, same_game, score)

HERE = Path(__file__).resolve().parent
ANNOTATORS = ["tom", "luc", "giao"]
REFERENCE = "tom"  # valeur provisoire quand les 3 annotateurs sont en désaccord complet
MAJORITY = 2

# Champ du profil -> champ de la table vocabulary
VOCAB_FIELD = {"preferred_mode": "mode", "complexity": "complexity", "luck": "luck",
               "preferred_types": "types", "preferred_themes": "themes"}

# Même sens, autre orthographe (ou libellé français de la table vocabulary) -> valeur de la table
SPELLING = {
    "preferred_themes": {"economic": "economy", "science fiction": "science_fiction",
                         "murder mystery": "mystery"},
    "preferred_types": {"ambiance": "party"},
}

REPLAY, TRY = "cited_games_to_replay", "cited_games_to_try"

# Métriques de evaluer_extraction.py reprises dans le rapport (annotateur noté comme l'IA)
METRICS = [
    ("Profils entièrement justes", lambda stats: stats["profiles_fully_correct"]),
    ("Mode (exactitude)", lambda stats: stats["preferred_mode"]["accuracy"]),
    ("Durée max (exactitude)", lambda stats: stats["max_game_duration_min"]["accuracy"]),
    ("Types (F1)", lambda stats: stats["preferred_types"]["f1"]),
    ("Thèmes (F1)", lambda stats: stats["preferred_themes"]["f1"]),
    ("Jeux cités (F1)", lambda stats: stats["all_games"]["f1"]),
]


def normalize(expected, who, player, out_of_vocab):
    """Corrige l'orthographe, retire les valeurs hors vocabulaire et les note dans out_of_vocab."""
    clean = dict(expected)
    for field, vocab_field in VOCAB_FIELD.items():
        allowed = DEFAULT_VOCAB[vocab_field]
        mapping = SPELLING.get(field, {})
        if field in SINGLE_FIELDS:
            value = mapping.get(clean[field], clean[field])
            if value is not None and value not in allowed:
                out_of_vocab.append((player, who, field, value))
                value = None
            clean[field] = value
        else:
            values = []
            for value in clean[field] or []:
                value = mapping.get(value, value)
                if value in allowed:
                    values.append(value)
                else:
                    out_of_vocab.append((player, who, field, value))
            clean[field] = values
    return clean


def vote_single(values):
    """values = {annotateur: valeur} -> (valeur gardée, désaccord complet ?)."""
    counts = Counter(json.dumps(v) for v in values.values())
    best, count = counts.most_common(1)[0]
    if count >= MAJORITY:
        return json.loads(best), False
    return values[REFERENCE], True


def vote_list(lists, games=False):
    """Garde chaque élément donné par au moins MAJORITY annotateurs (ordre de la REFERENCE d'abord)."""
    candidates = []
    for who in [REFERENCE] + [a for a in ANNOTATORS if a != REFERENCE]:
        for item in lists[who]:
            if not any((same_game(item, c) if games else item == c) for c in candidates):
                candidates.append(item)
    kept = []
    for item in candidates:
        votes = sum(any((same_game(item, x) if games else item == x) for x in lists[who]) for who in ANNOTATORS)
        if votes >= MAJORITY:
            kept.append(item)
    return kept


def vote_replay_try(profiles):
    """Jeux « à rejouer » / « à essayer » avec la convention « l'une ou l'autre »."""
    cited = {who: profiles[who][REPLAY] + profiles[who][TRY] for who in ANNOTATORS}
    replay, tried = [], []
    for game in vote_list(cited, games=True):
        in_replay = [any(same_game(game, g) for g in profiles[who][REPLAY]) for who in ANNOTATORS]
        in_try = [any(same_game(game, g) for g in profiles[who][TRY]) for who in ANNOTATORS]
        if any(in_replay):
            replay.append(game)
        if any(in_try):
            tried.append(game)
    return replay, tried


def same_field(a, b, field):
    """Deux annotateurs sont d'accord sur ce champ (convention « l'une ou l'autre » comprise)."""
    if field in SINGLE_FIELDS:
        return a[field] == b[field]
    if field in (REPLAY, TRY):
        return all(fully_field(x, y, f) for x, y in ((a, b), (b, a)) for f in (REPLAY, TRY))
    _, fp, fn = compare_list(a[field], b[field], games=field in GAME_FIELDS)
    return fp == 0 and fn == 0


def fully_field(expected, predicted, field):
    expected = resolve_either(expected, predicted)
    _, fp, fn = compare_list(expected[field], predicted[field], games=True)
    return fp == 0 and fn == 0


def main():
    files = {who: json.loads((HERE / "annotations" / f"{who}.json").read_text(encoding="utf-8"))
             for who in ANNOTATORS}
    count = len(files[REFERENCE]["players"])
    out_of_vocab, disagreements, merged_players = [], [], []
    normalized = {who: [] for who in ANNOTATORS}

    for index in range(count):
        base = files[REFERENCE]["players"][index]
        player = f"{base['scenario']} / {base['nickname']}"
        profiles = {}
        for who in ANNOTATORS:
            entry = files[who]["players"][index]
            assert entry["text"] == base["text"], f"textes différents pour {player} ({who})"
            profiles[who] = normalize(entry["expected"], who, player, out_of_vocab)
            normalized[who].append(profiles[who])

        merged, notes = {}, []
        for field in SINGLE_FIELDS:
            values = {who: profiles[who][field] for who in ANNOTATORS}
            merged[field], complete = vote_single(values)
            if complete:
                detail = ", ".join(json.dumps(v, ensure_ascii=False) for v in values.values())
                disagreements.append((player, base["text"], field, detail, merged[field]))
                notes.append(f"{field} à trancher ({detail})")
        for field in LIST_FIELDS + ["cited_games_to_avoid", "cited_owned_games"]:
            merged[field] = vote_list({who: profiles[who][field] for who in ANNOTATORS},
                                      games=field in GAME_FIELDS)
        merged[REPLAY], merged[TRY] = vote_replay_try(profiles)
        merged = {field: merged[field] for field in base["expected"]}  # ordre des clés d'origine
        merged_players.append({"scenario": base["scenario"], "nickname": base["nickname"], "text": base["text"],
                               "expected": merged, "to_check": " ; ".join(notes) or None})

    # --- Accord entre annotateurs ---------------------------------------------------------
    cells = count * len(ALL_FIELDS)
    all_agree_cells = sum(all(same_field(normalized[a][i], normalized[b][i], f) for a, b in combinations(ANNOTATORS, 2))
                          for i in range(count) for f in ALL_FIELDS)
    all_agree_profiles = sum(all(same_field(normalized[a][i], normalized[b][i], f)
                                 for a, b in combinations(ANNOTATORS, 2) for f in ALL_FIELDS) for i in range(count))
    pairwise = {}
    for a, b in combinations(ANNOTATORS, 2):
        rates = [sum(fully_correct(x[i], y[i]) for i in range(count)) / count
                 for x, y in ((normalized[a], normalized[b]), (normalized[b], normalized[a]))]
        pairwise[f"{a} / {b}"] = sum(rates) / 2
    versus_merged = {}
    for who in ANNOTATORS:
        rows = [{"expected": merged_players[i]["expected"], "predicted": normalized[who][i], "json_ok": True,
                 "fully_correct": fully_correct(merged_players[i]["expected"], normalized[who][i])}
                for i in range(count)]
        versus_merged[who] = score(rows)

    # --- Écriture --------------------------------------------------------------------------
    readme = ("Profils attendus pour l'évaluation de l'extraction (nœud 2a). Vérité terrain fusionnée "
              f"le 14 déc. 2026 par vote majoritaire (2 sur 3) des annotations de {', '.join(ANNOTATORS)} "
              "(eval/extraction/annotations/, script fusionner_annotations.py, détail dans fusion_rapport.md). "
              "N'étiqueter que ce que le TEXTE dit. « to_check » non null = désaccord complet à trancher en équipe.")
    (HERE / "attendus.json").write_text(json.dumps({"_readme": readme, "players": merged_players},
                                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    reference = files[REFERENCE]["players"]
    changes = []
    for i, merged_player in enumerate(merged_players):
        for field in ALL_FIELDS:
            before, after = reference[i]["expected"][field], merged_player["expected"][field]
            if before != after:
                changes.append((f"{merged_player['scenario']} / {merged_player['nickname']}", field, before, after))

    def dump(value):
        return json.dumps(value, ensure_ascii=False)

    lines = ["# Fusion des annotations E1 (extraction des profils)", "",
             f"Annotateurs : {', '.join(ANNOTATORS)}. {count} joueurs, {len(ALL_FIELDS)} champs par joueur.",
             "Généré par `fusionner_annotations.py` : ne pas modifier à la main, relancer le script.", "",
             "## Accord entre annotateurs", "",
             f"- Champs où les 3 annotateurs sont d'accord : {all_agree_cells / cells:.0%} ({all_agree_cells}/{cells})",
             f"- Profils identiques chez les 3 annotateurs : {all_agree_profiles / count:.0%} ({all_agree_profiles}/{count})",
             f"- Profils identiques entre deux annotateurs : {mean(pairwise.values()):.0%} en moyenne", "",
             "Un annotateur noté comme s'il était l'IA, contre la vérité fusionnée (même calcul que "
             "`evaluer_extraction.py`), moyenne et écart des annotateurs (sans les nommer) :", "",
             "| Métrique | Moyenne | Écart |", "|---|---|---|"]
    for label, pick in METRICS:
        values = [pick(stats) for stats in versus_merged.values()]
        lines.append(f"| {label} | {mean(values):.0%} | {min(values):.0%} à {max(values):.0%} |")
    lines += ["", "Limite : les 3 annotateurs sont partis du même fichier pré-rempli, ce qui gonfle l'accord.", "",
              "## Désaccords complets (à trancher en équipe)", ""]
    lines += [f"- **{p}** « {t} » : `{f}` : {d}. Valeur provisoire : {dump(v)}." for p, t, f, d, v in disagreements] \
        or ["- Aucun."]
    lines += ["", f"## Changements par rapport à l'annotation de {REFERENCE}", ""]
    lines += [f"- {p} : `{f}` {dump(b)} -> {dump(a)}" for p, f, b, a in changes] or ["- Aucun."]
    lines += ["", "## Valeurs hors vocabulaire retirées (besoins possibles)", "",
              "Orthographes ramenées au vocabulaire avant le vote : "
              + ", ".join(f"{k} -> {v}" for m in SPELLING.values() for k, v in m.items()) + ".", ""]
    lines += [f"- {p} : `{f}` = {dump(v)}" for p, who, f, v in out_of_vocab] or ["- Aucune."]
    (HERE / "fusion_rapport.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
