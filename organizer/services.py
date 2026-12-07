"""Validation de la saisie et appel au workflow n8n.

HYPOTHÈSE : le format JSON envoyé au webhook (bloc 1) et celui de la réponse (bloc 5)
sont encore « à trancher en équipe ». Ils sont regroupés ici pour être faciles à adapter.
"""
import logging
import secrets
from dataclasses import dataclass, field

import requests
from django.conf import settings

from .mock import mock_response

logger = logging.getLogger(__name__)

INPUT_MODES = {"A", "B", "A+B"}


class WorkflowError(Exception):
    """Erreur lisible par l'utilisateur lors de l'appel au workflow."""


@dataclass
class ValidationResult:
    payload: dict | None = None
    errors: list[str] = field(default_factory=list)


def _clean_text(value, max_len):
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def build_workflow_request(data: dict) -> ValidationResult:
    """Vérifie la saisie du formulaire et construit le JSON envoyé au webhook (bloc 1)."""
    errors = []
    max_len = settings.MAX_TEXT_LENGTH

    mode = data.get("input_mode")
    if mode not in INPUT_MODES or mode not in settings.ENABLED_INPUT_MODES:
        errors.append("Mode de saisie inconnu.")
        mode = "A"

    party = data.get("party") or {}
    date = _clean_text(party.get("date"), 10)
    if not date:
        errors.append("Indiquez la date de la soirée.")
    start_time = _clean_text(party.get("start_time"), 5) or None
    try:
        duration = int(party.get("total_duration_min"))
    except (TypeError, ValueError):
        duration = None
    if duration not in settings.PARTY_DURATION_OPTIONS:
        errors.append("Choisissez un temps disponible dans la liste.")

    players = []
    for raw in data.get("players") or []:
        nickname = _clean_text(raw.get("nickname"), 40)
        text = _clean_text(raw.get("text"), max_len) if mode != "B" else ""
        if nickname or text:
            players.append({"nickname": nickname, "text": text or None})

    if len(players) < 2:
        errors.append("Ajoutez au moins 2 joueurs.")
    if len(players) > settings.MAX_PLAYERS:
        errors.append(f"{settings.MAX_PLAYERS} joueurs maximum.")
    if any(not p["nickname"] for p in players):
        errors.append("Chaque joueur doit avoir un pseudo.")
    nicknames = [p["nickname"].casefold() for p in players if p["nickname"]]
    if len(set(nicknames)) != len(nicknames):
        errors.append("Deux joueurs ont le même pseudo.")
    if mode == "A" and any(not p["text"] for p in players):
        errors.append("Chaque joueur doit écrire au moins quelques mots (même « j'aime tout »).")

    organizer_text = _clean_text(data.get("organizer_text"), max_len * 3) if mode != "A" else ""
    if mode != "A" and not organizer_text:
        errors.append("Écrivez le message de l'organisateur.")

    if errors:
        return ValidationResult(errors=errors)

    payload = {
        "party": {
            "party_id": f"soiree-{date}-{secrets.token_hex(3)}",
            "date": date,
            "start_time": start_time,
            "total_duration_min": duration,
        },
        "input_mode": mode,
        "players": players,
        "organizer_text": organizer_text or None,
    }
    return ValidationResult(payload=payload)


def _normalize_response(data):
    """n8n peut renvoyer un tableau d'items ou un objet {"json": ...} : on ramène à un objet."""
    if isinstance(data, list):
        data = data[0] if data else {}
    if isinstance(data, dict) and "json" in data and "proposals" not in data:
        data = data["json"]
    if not isinstance(data, dict):
        raise WorkflowError("Réponse du workflow inattendue (objet JSON attendu).")
    return data


def call_workflow(payload: dict) -> dict:
    """Envoie la requête au webhook n8n et renvoie sa réponse (bloc 5)."""
    url = settings.N8N_WEBHOOK_URL
    if not url or url == "mock":
        return mock_response(payload)

    headers = {"Content-Type": "application/json"}
    if settings.N8N_WEBHOOK_AUTH_HEADER:
        headers[settings.N8N_WEBHOOK_AUTH_HEADER] = settings.N8N_WEBHOOK_AUTH_VALUE

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=settings.N8N_TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise WorkflowError(f"Le workflow n'a pas répondu dans les {settings.N8N_TIMEOUT_SECONDS} s.") from exc
    except requests.RequestException as exc:
        logger.exception("Appel au webhook impossible")
        raise WorkflowError("Impossible de joindre le workflow n8n (URL incorrecte ou workflow inactif).") from exc

    if resp.status_code >= 400:
        logger.error("Webhook n8n en erreur %s : %s", resp.status_code, resp.text[:500])
        raise WorkflowError(f"Le workflow a répondu avec une erreur (HTTP {resp.status_code}).")
    try:
        data = resp.json()
    except ValueError as exc:
        logger.error("Réponse non JSON : %s", resp.text[:500])
        raise WorkflowError("Réponse du workflow illisible (JSON attendu).") from exc
    return _normalize_response(data)
