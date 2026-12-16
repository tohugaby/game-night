"""Page « Fiabilité de l'IA » : lecture des fichiers de mesure E1 et mise en forme pour l'affichage.

Les fichiers viennent de eval/extraction/evaluer_extraction.py (dossier resultats/, ignoré par git).
On les charge en base avec « python manage.py import_measurements » (voir eval/README.md).
"""
import json
import re
from datetime import datetime
from pathlib import Path

from django.utils import timezone

# Date de la vérité terrain fusionnée (3 annotateurs) : une mesure plus ancienne a été notée
# contre l'annotation d'un seul membre, elle n'est donc pas tout à fait comparable.
MERGED_GROUND_TRUTH_SINCE = datetime(2026, 12, 14)

# Lignes du tableau : (clé dans metrics, sous-clé, libellé, type d'affichage, explication affichée).
F1_HELP = "F1 : équilibre entre ce que l'IA trouve et ce qu'elle ajoute à tort (100 % = liste parfaite)."
FIELD_ROWS = [
    ("profiles_fully_correct", None, "Profils entièrement justes", "pct",
     "Part des 66 joueurs dont l'IA a rempli tout le profil sans aucune erreur."),
    ("preferred_mode", "accuracy", "Mode de jeu (exactitude)", "pct",
     "Compétitif, coopératif ou mixte : part des joueurs où l'IA donne la bonne valeur, "
     "ou ne met rien quand le texte n'en parle pas."),
    ("complexity", "accuracy", "Complexité (exactitude)", "pct",
     "Poids des règles (simple, moyen, lourd) : part des joueurs où la valeur est exacte."),
    ("luck", "accuracy", "Hasard (exactitude)", "pct",
     "Peu, moyen ou beaucoup de hasard : part des joueurs où la valeur est exacte."),
    ("max_game_duration_min", "accuracy", "Durée max (exactitude)", "pct",
     "Durée maximale d'un jeu en minutes (« rapide » = 30) : part des joueurs où elle est exacte."),
    ("preferred_types", "f1", "Types de jeux (F1)", "pct",
     "Genres demandés (stratégie, ambiance, famille…). " + F1_HELP),
    ("preferred_themes", "f1", "Univers (F1)", "pct",
     "Thèmes demandés (horreur, fantasy, nature…). " + F1_HELP),
    ("all_games", "f1", "Jeux cités (F1)", "pct",
     "Jeux nommés par les joueurs, rangés dans la bonne liste (à rejouer, à essayer, à éviter, possédés). " + F1_HELP),
    ("guessed", None, "Valeurs devinées par passage", "count",
     "Champs remplis par l'IA alors que le texte n'en disait rien. Objectif : 0."),
    ("json_invalid", None, "JSON invalides", "count",
     "Réponses de l'IA illisibles par le workflow. Objectif : 0."),
]
SETTINGS_HELP = ("Température de l'IA (0 = réponses les plus constantes) et nombre de passages sur les 66 textes ; "
                 "les chiffres affichés sont la moyenne des passages.")
MEASURE_HELP = "Une colonne = une mesure, nommée d'après la version de la consigne de l'IA testée."
HUMAN_HELP = ("Un membre de l'équipe noté comme s'il était l'IA, contre la réponse retenue par l'équipe "
              "(moyenne des trois annotateurs) : le plafond réaliste.")
SINGLE_FIELDS = ["preferred_mode", "complexity", "luck", "max_game_duration_min"]

# Référence humaine : un annotateur noté comme s'il était l'IA, contre la vérité fusionnée.
# Source : eval/extraction/fusion_rapport.md (moyenne des 3 annotateurs, 14 déc.).
HUMAN_REFERENCE = {
    "profiles_fully_correct": 0.89,
    "preferred_mode": 0.95,
    "max_game_duration_min": 1.0,
    "preferred_types": 0.79,
    "preferred_themes": 0.92,
    "all_games": 0.99,
}

STAMP = re.compile(r"(\d{4}-\d{2}-\d{2})_(\d{4})")


def read_result_file(path):
    """Lit un fichier de résultats et renvoie les champs du modèle ExtractionMeasure (sans le libellé)."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    metrics = data["metrics"]
    settings = data.get("settings", {})
    match = STAMP.search(path.name)
    if match:  # l'heure est dans le nom du fichier (heure locale du poste qui a lancé la mesure)
        measured = datetime.strptime(" ".join(match.groups()), "%Y-%m-%d %H%M")
    else:
        measured = datetime.fromtimestamp(path.stat().st_mtime)
    return {
        "measured_at": timezone.make_aware(measured) if timezone.is_naive(measured) else measured,
        "ground_truth": "merged" if measured >= MERGED_GROUND_TRUTH_SINCE else "old",
        "model_name": settings.get("model", ""),
        "temperature": settings.get("temperature"),
        "json_schema": bool(settings.get("schema")),
        "runs": settings.get("runs") or 1,
        "players": metrics.get("players") or 0,
        "profiles_fully_correct": metrics["profiles_fully_correct"],
        "metrics": metrics,
        "metrics_per_run": data.get("metrics_per_run") or [],
    }


def default_label(fields):
    """Libellé provisoire quand aucun n'est donné : « 15/12 02:51, t 0,2 »."""
    local = timezone.localtime(fields["measured_at"])
    temp = fields.get("temperature")
    temp_text = f", t {str(temp).replace('.', ',')}" if temp is not None else ""
    return f"{local:%d/%m %H:%M}{temp_text}{', schéma' if fields.get('json_schema') else ''}"


def metric_value(metrics, key, sub):
    """Valeur d'une ligne du tableau pour une mesure (None si absente du fichier)."""
    if key == "guessed":  # total des valeurs devinées sur les 4 champs simples
        values = [metrics.get(f, {}).get("guessed") for f in SINGLE_FIELDS]
        return sum(values) if all(v is not None for v in values) else None
    value = metrics.get(key)
    if sub:
        value = value.get(sub) if isinstance(value, dict) else None
    return value


def format_value(value, kind):
    if value is None:
        return "–"
    if kind == "pct":
        text = f"{value * 100:.1f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") + " %"
    return f"{round(value, 1):g}".replace(".", ",")


def table_rows(measures):
    """Une ligne par champ : valeurs de chaque mesure, puis la référence humaine."""
    rows = []
    for key, sub, label, kind, help_text in FIELD_ROWS:
        cells = [format_value(metric_value(m.metrics, key, sub), kind) for m in measures]
        human = HUMAN_REFERENCE.get(key)
        rows.append({"label": label, "help": help_text, "cells": cells, "human": format_value(human, kind) if human else "",
                     "main": key == "profiles_fully_correct"})
    return rows


def chart(measures, width=1100, height=320):
    """Géométrie du graphique SVG (calculée ici, dessinée par le gabarit) : axe 0-100 %,
    un point par mesure dans l'ordre chronologique, barre min-max des passages, référence humaine."""
    left, right, top, bottom = 48, 16, 20, 64
    plot_w, plot_h = width - left - right, height - top - bottom

    def y(value):
        return round(top + plot_h * (1 - value), 1)

    count = len(measures)
    step = plot_w / count if count else plot_w
    points = []
    for i, m in enumerate(measures):
        x = round(left + step * (i + 0.5), 1)
        runs = [r.get("profiles_fully_correct") for r in m.metrics_per_run if r.get("profiles_fully_correct") is not None]
        low, high = (min(runs), max(runs)) if len(runs) > 1 else (None, None)
        points.append({
            "x": x, "y": y(m.profiles_fully_correct), "value": format_value(m.profiles_fully_correct, "pct"),
            "label": m.label, "date": timezone.localtime(m.measured_at), "old": m.ground_truth == "old",
            "low_y": y(low) if low is not None else None, "high_y": y(high) if high is not None else None,
            "range": f"{format_value(low, 'pct')} à {format_value(high, 'pct')}" if low is not None else "",
            "runs": m.runs, "hit_x": round(x - step / 2, 1), "hit_w": round(step, 1),
        })
    human = HUMAN_REFERENCE["profiles_fully_correct"]
    return {
        "width": width, "height": height, "left": left, "right": width - right, "top": top,
        "bottom": top + plot_h, "plot_h": plot_h, "axis_x": left - 8, "label_y": top + plot_h + 22, "date_y": top + plot_h + 40,
        "grid": [{"y": y(v / 100), "label": f"{v} %"} for v in (0, 25, 50, 75, 100)],
        "line": " ".join(f"{p['x']},{p['y']}" for p in points),
        "points": points,
        "human_y": y(human), "human_label": format_value(human, "pct"),
    }
