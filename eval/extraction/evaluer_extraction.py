"""Évaluation de l'extraction des profils (nœud n8n « 2a. IA : profil depuis le texte »).

Principe : on envoie à gpt-4o-mini, via le proxy LiteLLM de Jedha, exactement le même prompt que
le nœud 2a (lu dans n8n/workflow_game_night.json, donc toujours à jour), pour chaque texte libre des
15 scénarios de démo. On compare la réponse au profil attendu écrit à la main (attendus.json).

Métriques (voir eval/README.md) :
- champs à valeur unique (mode, complexité, hasard, durée) : exactitude (accuracy), et nombre de
  valeurs « devinées » (l'IA remplit un champ alors que le texte ne dit rien) ;
- listes (types, thèmes, jeux cités) : précision, rappel et F1 ;
- profils entièrement justes, et réponses JSON invalides.

Usage (depuis la racine du dépôt) :
    python eval/extraction/evaluer_extraction.py                    # 1 passage, réglages du nœud 2a
    python eval/extraction/evaluer_extraction.py --temperature 0.2  # ancien réglage, pour un avant/après
    python eval/extraction/evaluer_extraction.py --runs 3           # stabilité sur 3 passages
    python eval/extraction/evaluer_extraction.py --schema           # Structured Outputs (json_schema strict)
    python eval/extraction/evaluer_extraction.py --self-test        # vérifie le calcul, sans appel IA

Variables d'environnement (.env à la racine accepté) :
    LITELLM_API_KEY   clé du proxy LiteLLM Jedha (la même que la credential OpenAI de n8n)
    LITELLM_BASE_URL  facultatif, https://litellm.jedha.co par défaut
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]  # racine du dépôt
HERE = Path(__file__).resolve().parent
WORKFLOW = ROOT / "n8n" / "workflow_game_night.json"
NODE_NAME = "2a. IA : profil depuis le texte"

SINGLE_FIELDS = ["preferred_mode", "complexity", "luck", "max_game_duration_min"]
LIST_FIELDS = ["preferred_types", "preferred_themes"]
GAME_FIELDS = ["cited_games_to_replay", "cited_games_to_try", "cited_games_to_avoid", "cited_owned_games"]
ALL_FIELDS = SINGLE_FIELDS + LIST_FIELDS + GAME_FIELDS

# Liste par défaut = celle du site en mode démo (organizer/vocabulary.py), avec les noms de la
# table vocabulary (preferred_mode -> mode). --vocab permet d'utiliser l'export réel de Supabase.
DEFAULT_VOCAB = {
    "complexity": ["easy", "medium", "hard"],
    "experience": ["beginner", "casual", "expert"],
    "luck": ["low", "medium", "high"],
    "mode": ["competitive", "cooperative", "mixed"],
    "themes": ["fantasy", "adventure", "science_fiction", "horror", "economy", "war", "historical",
               "civilization", "nature", "mystery", "humor", "party"],
    "types": ["strategy", "thematic", "family", "party", "abstract", "wargame", "children",
              "customizable_card_game"],
}


# ---------------------------------------------------------------------------
# 1. Prompt du nœud 2a, lu dans l'export du workflow
# ---------------------------------------------------------------------------
def load_node():
    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    node = next(n for n in workflow["nodes"] if n["name"] == NODE_NAME)
    params = node["parameters"]
    messages = params["responses"]["values"]
    system = next(m["content"] for m in messages if m.get("role") == "system")
    user = next(m["content"] for m in messages if m.get("role") != "system")
    return {
        "model": params["modelId"]["value"],
        "temperature": params.get("options", {}).get("temperature", 0.2),
        "system": system.lstrip("="),  # « = » au début = expression n8n
        "user": user.lstrip("="),
    }


def render(node, vocab, text):
    """Remplace les deux expressions n8n du prompt, comme le ferait n8n."""
    system = node["system"].replace("{{ JSON.stringify($json.vocab) }}",
                                    json.dumps(vocab, ensure_ascii=False, separators=(",", ":")))
    user = re.sub(r"\{\{.*?\}\}", lambda _m: text if text else "(empty)", node["user"])
    if "{{" in system or "{{" in user:
        sys.exit("Le prompt du nœud 2a contient une expression n8n inconnue : adapter render().")
    return system, user


# ---------------------------------------------------------------------------
# 2. Appel au modèle (proxy LiteLLM, API compatible OpenAI)
# ---------------------------------------------------------------------------
def json_schema(vocab):
    """Schéma strict : le modèle ne peut renvoyer que des valeurs autorisées (option --schema)."""
    def one_of(values):
        return {"type": ["string", "null"], "enum": values + [None]}

    def list_of(values):
        return {"type": "array", "items": {"type": "string", "enum": values}}

    games = {"type": "array", "items": {"type": "string"}}
    props = {
        "preferred_mode": one_of(vocab["mode"]),
        "preferred_types": list_of(vocab["types"]),
        "preferred_themes": list_of(vocab["themes"]),
        "complexity": one_of(vocab["complexity"]),
        "luck": one_of(vocab["luck"]),
        "max_game_duration_min": {"type": ["integer", "null"]},
        "cited_games_to_replay": games, "cited_games_to_try": games,
        "cited_games_to_avoid": games, "cited_owned_games": games,
        "personal_note": {"type": ["string", "null"]},
        "wishes_en": {"type": ["string", "null"]},
    }
    return {"type": "json_schema", "json_schema": {
        "name": "player_profile", "strict": True,
        "schema": {"type": "object", "properties": props, "required": list(props),
                   "additionalProperties": False}}}


def call_model(node, vocab, text, temperature, use_schema, base_url, api_key):
    system, user = render(node, vocab, text)
    body = {
        "model": node["model"],
        "temperature": temperature,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": json_schema(vocab) if use_schema else {"type": "json_object"},
    }
    for attempt in range(3):  # même logique que « Retry On Fail » dans n8n
        try:
            resp = requests.post(f"{base_url}/v1/chat/completions", json=body, timeout=60,
                                 headers={"Authorization": f"Bearer {api_key}"})
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content), True
        except json.JSONDecodeError:
            return {}, False  # JSON invalide : compté comme une erreur, pas réessayé
        except (requests.RequestException, KeyError) as exc:
            if attempt == 2:
                raise SystemExit(f"Appel au modèle impossible : {exc}")
            time.sleep(2)


# ---------------------------------------------------------------------------
# 3. Comparaison
# ---------------------------------------------------------------------------
def norm_game(name):
    """« Télestrations » et « telestrations » sont le même jeu : minuscules, sans accents ni ponctuation."""
    name = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", name).strip()


def same_game(a, b):
    a, b = norm_game(a), norm_game(b)
    return a == b or (len(a) >= 4 and len(b) >= 4 and (a in b or b in a))  # « Descent » ~ « Descent 2e »


def compare_list(expected, predicted, games=False):
    """Renvoie (vrais positifs, faux positifs, faux négatifs) pour une liste."""
    expected, predicted = list(expected or []), list(predicted or [])
    if not games:
        exp, pred = set(expected), set(predicted)
        return len(exp & pred), len(pred - exp), len(exp - pred)
    tp, remaining = 0, expected[:]
    for item in predicted:
        match = next((e for e in remaining if same_game(e, item)), None)
        if match is not None:
            tp += 1
            remaining.remove(match)
    return tp, len(predicted) - tp, len(remaining)


def resolve_either(expected, predicted):
    """Un jeu attendu à la fois dans « à rejouer » et « à essayer » veut dire « l'une OU l'autre liste »
    (ex. « Avalon ! Avalon ! »). On le garde dans la liste que l'IA a choisie (les deux si elle a mis
    les deux, « à rejouer » si elle n'a mis aucune des deux), pour ne pas compter d'erreur à tort."""
    replay, tried = "cited_games_to_replay", "cited_games_to_try"
    expected = dict(expected)
    either = [g for g in expected[replay] if any(same_game(g, t) for t in expected[tried])]
    for game in either:
        in_replay = any(same_game(game, p) for p in predicted.get(replay) or [])
        in_try = any(same_game(game, p) for p in predicted.get(tried) or [])
        if in_try and not in_replay:
            expected[replay] = [g for g in expected[replay] if not same_game(g, game)]
        if in_replay and not in_try or not (in_replay or in_try):
            expected[tried] = [g for g in expected[tried] if not same_game(g, game)]
    return expected


def score(rows):
    """rows = [{expected, predicted, json_ok}] -> dictionnaire de métriques."""
    rows = [dict(r, expected=resolve_either(r["expected"], r["predicted"])) for r in rows]
    stats = {"players": len(rows), "json_invalid": sum(not r["json_ok"] for r in rows)}
    for field in SINGLE_FIELDS:
        correct = sum(r["expected"][field] == r["predicted"].get(field) for r in rows)
        guessed = sum(r["expected"][field] is None and r["predicted"].get(field) is not None for r in rows)
        missed = sum(r["expected"][field] is not None and r["predicted"].get(field) is None for r in rows)
        stats[field] = {"accuracy": round(correct / len(rows), 3), "guessed": guessed, "missed": missed}
    for field in LIST_FIELDS + GAME_FIELDS + ["all_games"]:
        tp = fp = fn = 0
        for r in rows:
            fields = GAME_FIELDS if field == "all_games" else [field]
            for f in fields:
                a, b, c = compare_list(r["expected"][f], r["predicted"].get(f), games=f in GAME_FIELDS)
                tp, fp, fn = tp + a, fp + b, fn + c
        precision = tp / (tp + fp) if tp + fp else 1.0
        recall = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        stats[field] = {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
                        "true_pos": tp, "false_pos": fp, "false_neg": fn}
    stats["profiles_fully_correct"] = round(sum(r["fully_correct"] for r in rows) / len(rows), 3)
    return stats


def fully_correct(expected, predicted):
    expected = resolve_either(expected, predicted)
    for field in SINGLE_FIELDS:
        if expected[field] != predicted.get(field):
            return False
    for field in LIST_FIELDS + GAME_FIELDS:
        _, fp, fn = compare_list(expected[field], predicted.get(field), games=field in GAME_FIELDS)
        if fp or fn:
            return False
    return True


# ---------------------------------------------------------------------------
# 4. Affichage et sauvegarde
# ---------------------------------------------------------------------------
def print_report(stats, label):
    print(f"\n=== {label} : {stats['players']} joueurs ===")
    print(f"JSON invalides : {stats['json_invalid']}")
    print(f"Profils entièrement justes : {stats['profiles_fully_correct']:.0%}")
    print("\nChamps à valeur unique        exactitude  devinés  oubliés")
    for f in SINGLE_FIELDS:
        s = stats[f]
        print(f"  {f:<28}{s['accuracy']:>9.0%}{s['guessed']:>9}{s['missed']:>9}")
    print("\nListes                        précision   rappel       F1")
    for f in LIST_FIELDS + GAME_FIELDS + ["all_games"]:
        s = stats[f]
        print(f"  {f:<28}{s['precision']:>9.0%}{s['recall']:>9.0%}{s['f1']:>9.0%}")


def mean_stats(all_stats):
    """Moyenne de plusieurs passages (--runs), champ par champ."""
    def avg(values):
        return round(sum(values) / len(values), 3)
    out = {"players": all_stats[0]["players"], "json_invalid": avg([s["json_invalid"] for s in all_stats]),
           "profiles_fully_correct": avg([s["profiles_fully_correct"] for s in all_stats])}
    for key, value in all_stats[0].items():
        if isinstance(value, dict):
            out[key] = {k: avg([s[key][k] for s in all_stats]) for k in value}
    return out


def main():
    parser = argparse.ArgumentParser(description="Évalue l'extraction des profils (nœud 2a).")
    parser.add_argument("--temperature", type=float, help="par défaut : celle du nœud 2a")
    parser.add_argument("--runs", type=int, default=1, help="nombre de passages (stabilité)")
    parser.add_argument("--schema", action="store_true", help="Structured Outputs (json_schema strict)")
    parser.add_argument("--vocab", type=Path, help="JSON {champ: [valeurs]} exporté du nœud 1b")
    parser.add_argument("--self-test", action="store_true", help="vérifie le calcul sans appeler l'IA")
    args = parser.parse_args()

    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    labels = json.loads((HERE / "attendus.json").read_text(encoding="utf-8"))["players"]
    node = load_node()
    vocab = json.loads(args.vocab.read_text(encoding="utf-8")) if args.vocab else DEFAULT_VOCAB
    temperature = node["temperature"] if args.temperature is None else args.temperature

    if args.self_test:  # prédiction = attendu : tout doit valoir 100 %
        rows = [{"expected": p["expected"], "predicted": dict(p["expected"]), "json_ok": True,
                 "fully_correct": True} for p in labels]
        stats = score(rows)
        print_report(stats, "Auto-test (prédiction = attendu)")
        ok = stats["profiles_fully_correct"] == 1 and all(stats[f]["accuracy"] == 1 for f in SINGLE_FIELDS)
        render(node, vocab, "test")  # vérifie aussi que le prompt se remplit
        sys.exit(0 if ok else 1)

    api_key = os.environ.get("LITELLM_API_KEY")
    if not api_key:
        sys.exit("LITELLM_API_KEY manquante (dans .env ou l'environnement).")
    base_url = os.environ.get("LITELLM_BASE_URL", "https://litellm.jedha.co").rstrip("/")

    label = f"{node['model']}, température {temperature}, {'json_schema strict' if args.schema else 'json_object'}"
    all_stats, details = [], []
    for run in range(1, args.runs + 1):
        rows = []
        for i, player in enumerate(labels, 1):
            print(f"\rPassage {run}/{args.runs} : joueur {i}/{len(labels)}", end="", flush=True)
            predicted, ok = call_model(node, vocab, player["text"], temperature, args.schema, base_url, api_key)
            rows.append({"scenario": player["scenario"], "nickname": player["nickname"], "run": run,
                         "text": player["text"], "expected": player["expected"], "predicted": predicted,
                         "json_ok": ok, "fully_correct": ok and fully_correct(player["expected"], predicted)})
        print()
        all_stats.append(score(rows))
        details.extend(rows)

    stats = all_stats[0] if args.runs == 1 else mean_stats(all_stats)
    print_report(stats, label + (f", moyenne de {args.runs} passages" if args.runs > 1 else ""))

    errors = [r for r in details if not r["fully_correct"]]
    print(f"\nProfils avec au moins une erreur : {len(errors)} (détail dans le fichier de résultats)")

    out_dir = HERE / "resultats"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    out = out_dir / f"{stamp}_t{temperature}{'_schema' if args.schema else ''}.json"
    out.write_text(json.dumps({"settings": {"model": node["model"], "temperature": temperature,
                                            "schema": args.schema, "runs": args.runs},
                               "metrics": stats, "metrics_per_run": all_stats, "errors": errors},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Résultats : {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
