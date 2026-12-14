"""Validation de la saisie et appel au workflow n8n.

Le JSON envoyé suit le contrat V1 arrêté par l'équipe le 8 déc. 2026 (voir README).
HYPOTHÈSE : le format de la réponse (bloc 5) reste à trancher en équipe.
"""
import logging
import secrets
import time
from dataclasses import dataclass, field
from datetime import date, time as dtime

import requests
from django.conf import settings

from .mock import mock_response
from .vocabulary import allowed_values, get_vocabulary

logger = logging.getLogger(__name__)

GAME_LISTS = ("owned_games", "games_to_replay", "games_to_try", "games_to_avoid")
SINGLE_CHOICES = ("experience", "preferred_mode", "complexity", "luck")
MULTI_CHOICES = ("preferred_types", "preferred_themes")
# Champ du joueur -> liste de valeurs du vocabulaire
VOCAB_FIELD = {"preferred_types": "types", "preferred_themes": "themes"}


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


def _parse_time(value):
    value = _clean_text(value, 5)
    if not value:
        return None
    try:
        return dtime.fromisoformat(value).strftime("%H:%M")
    except ValueError:
        return False


def _parse_int(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return False


def _clean_games(raw, label, who, errors):
    """Liste de jeux choisis par autocomplétion : [{"bgg_id": int, "name": str}], sans doublon."""
    games, seen = [], set()
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        bgg_id = _parse_int(item.get("bgg_id"))
        name = _clean_text(item.get("name"), 200)
        if not bgg_id or bgg_id < 1 or not name:
            errors.append(f"{who} : jeu invalide dans « {label} » (choisissez-le dans la liste proposée).")
            continue
        if bgg_id not in seen:
            seen.add(bgg_id)
            games.append({"bgg_id": bgg_id, "name": name})
    if len(games) > settings.MAX_GAMES_PER_LIST:
        errors.append(f"{who} : {settings.MAX_GAMES_PER_LIST} jeux maximum dans « {label} ».")
    return games


GAME_LIST_LABELS = {
    "owned_games": "jeux possédés",
    "games_to_replay": "à rejouer",
    "games_to_try": "à essayer",
    "games_to_avoid": "à éviter",
}


def _clean_player_info(raw, who, vocab, errors):
    """player_info du contrat V1. Tout est facultatif sauf l'âge ; null = indifférent."""
    raw = raw if isinstance(raw, dict) else {}
    info = {}

    age = _parse_int(raw.get("age"))
    if age is None:
        errors.append(f"{who} : l'âge est obligatoire.")
    elif age is False or not 1 <= age <= settings.MAX_PLAYER_AGE:
        errors.append(f"{who} : âge invalide.")
        age = None
    info["age"] = age

    for key in SINGLE_CHOICES:
        value = raw.get(key) or None
        if value is not None and value not in allowed_values(vocab, key):
            errors.append(f"{who} : valeur inconnue pour {key}.")
            value = None
        info[key] = value

    for key in MULTI_CHOICES:
        allowed = allowed_values(vocab, VOCAB_FIELD[key])
        values = [v for v in (raw.get(key) or []) if isinstance(v, str)]
        unknown = [v for v in values if v not in allowed]
        if unknown:
            errors.append(f"{who} : valeur inconnue pour {key}.")
        values = list(dict.fromkeys(v for v in values if v in allowed))
        info[key] = values or None  # aucune case cochée = indifférent

    duration = _parse_int(raw.get("max_game_duration_min"))
    if duration is False or (duration is not None and not 5 <= duration <= 600):
        errors.append(f"{who} : durée max par jeu invalide (entre 5 et 600 minutes).")
        duration = None
    info["max_game_duration_min"] = duration

    for key in GAME_LISTS:
        info[key] = _clean_games(raw.get(key), GAME_LIST_LABELS[key], who, errors)

    # Ordre des clés identique au contrat V1.
    order = ["age", "experience", "preferred_mode", "preferred_types", "preferred_themes", "complexity",
             "luck", "max_game_duration_min", *GAME_LISTS]
    return {k: info[k] for k in order}


def build_workflow_request(data: dict) -> ValidationResult:
    """Vérifie la saisie du formulaire et construit le JSON envoyé au webhook (contrat V1)."""
    errors = []
    max_len = settings.MAX_TEXT_LENGTH
    vocab = get_vocabulary()

    party = data.get("party") if isinstance(data.get("party"), dict) else {}
    party_date = _clean_text(party.get("date"), 10)
    try:
        date.fromisoformat(party_date)
    except ValueError:
        errors.append("Indiquez la date de la soirée.")
    start_time = _parse_time(party.get("start_time"))
    end_time = _parse_time(party.get("end_time"))
    if not start_time:
        errors.append("Indiquez l'heure de début.")
    if not end_time:
        errors.append("Indiquez l'heure de fin.")
    if start_time and end_time and start_time == end_time:
        errors.append("L'heure de fin doit être différente de l'heure de début.")
    organizer_note = _clean_text(party.get("organizer_note"), max_len) or None

    players = []
    raw_players = data.get("players") if isinstance(data.get("players"), list) else []
    for index, raw in enumerate(raw_players, start=1):
        if not isinstance(raw, dict):
            continue
        nickname = _clean_text(raw.get("nickname"), 40)
        who = nickname or f"Joueur {index}"
        if not nickname:
            errors.append(f"Joueur {index} : le pseudo est obligatoire.")
        players.append({
            "nickname": nickname,
            "text": _clean_text(raw.get("text"), max_len) or None,
            "player_info_source": "formulaire",  # "profil" en V2 (profil enregistré)
            "player_info": _clean_player_info(raw.get("player_info"), who, vocab, errors),
        })

    if len(players) < 2:
        errors.append("Ajoutez au moins 2 joueurs.")
    if len(players) > settings.MAX_PLAYERS:
        errors.append(f"{settings.MAX_PLAYERS} joueurs maximum.")
    nicknames = [p["nickname"].casefold() for p in players if p["nickname"]]
    if len(set(nicknames)) != len(nicknames):
        errors.append("Deux joueurs ont le même pseudo.")

    if errors:
        return ValidationResult(errors=list(dict.fromkeys(errors)))

    payload = {
        "party": {
            "party_id": f"soiree-{party_date}-{secrets.token_hex(3)}",
            "date": party_date,
            "start_time": start_time,
            "end_time": end_time,  # peut être après minuit (end_time < start_time = lendemain)
            "organizer_note": organizer_note,
        },
        "players": players,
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


def _workflow_error(data):
    """Message lisible si n8n signale une erreur, sinon None.

    Format renvoyé par la branche d'erreur du workflow (nœud « Réponse erreur au site ») :
    {"status": "error", "error": {"step": "6b. Recherche jeux", "message": "..."}}.
    Les erreurs génériques de n8n ({"message": "Error in workflow"}) sont aussi reconnues.
    """
    if isinstance(data, list):
        data = data[0] if data else {}
    if not isinstance(data, dict):
        return None
    error = data.get("error")
    if data.get("status") != "error" and not isinstance(error, dict):
        return None
    error = error if isinstance(error, dict) else {"message": error or data.get("message")}
    step = _clean_text(error.get("step"), 120)
    detail = _clean_text(error.get("message"), 300) or "erreur sans détail"
    if step:
        return f"Le workflow a échoué à l'étape « {step} » : {detail}"
    return f"Le workflow a échoué : {detail}"


def _error_body(resp):
    """Corps JSON d'une réponse d'erreur n8n, ou None s'il n'est pas lisible."""
    try:
        return resp.json()
    except ValueError:
        return None


def call_workflow(payload: dict) -> dict:
    """Envoie la requête au webhook n8n et renvoie sa réponse (bloc 5)."""
    url = settings.N8N_WEBHOOK_URL
    if not url or url == "mock":
        if settings.MOCK_DELAY_SECONDS > 0:
            time.sleep(settings.MOCK_DELAY_SECONDS)  # simule la durée du vrai workflow
        return mock_response(payload)

    headers = {"Content-Type": "application/json"}
    if settings.N8N_WEBHOOK_TOKEN:
        headers[settings.N8N_WEBHOOK_TOKEN_HEADER] = settings.N8N_WEBHOOK_TOKEN

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=settings.N8N_TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise WorkflowError(f"Le workflow n'a pas répondu dans les {settings.N8N_TIMEOUT_SECONDS} s.") from exc
    except requests.RequestException as exc:
        logger.exception("Appel au webhook impossible")
        raise WorkflowError("Impossible de joindre le workflow n8n (URL incorrecte ou workflow inactif).") from exc

    if resp.status_code in (401, 403):
        # On ne journalise que le code et la présence du jeton, jamais sa valeur.
        logger.error("Webhook n8n refusé (HTTP %s), jeton configuré : %s",
                     resp.status_code, bool(settings.N8N_WEBHOOK_TOKEN))
        if settings.N8N_WEBHOOK_TOKEN:
            raise WorkflowError("Le workflow a refusé l'accès : le jeton N8N_WEBHOOK_TOKEN ne correspond pas "
                                "à celui de la credential Header Auth dans n8n.")
        raise WorkflowError("Le workflow est protégé par un jeton : renseignez N8N_WEBHOOK_TOKEN dans le .env "
                            "puis relancez le site.")
    if resp.status_code >= 400:
        logger.error("Webhook n8n en erreur %s : %s", resp.status_code, resp.text[:500])
        body = _error_body(resp)
        message = _workflow_error(body)
        if message is None and isinstance(body, dict) and body.get("message"):
            message = f"Le workflow a échoué : {_clean_text(body['message'], 300)}"
        raise WorkflowError(message or f"Le workflow a répondu avec une erreur (HTTP {resp.status_code}).")
    try:
        data = resp.json()
    except ValueError as exc:
        logger.error("Réponse non JSON : %s", resp.text[:500])
        raise WorkflowError("Réponse du workflow illisible (JSON attendu).") from exc
    # Branche d'erreur réglée avec un code 200 : on la reconnaît quand même.
    message = _workflow_error(data)
    if message:
        logger.error("Workflow n8n en échec : %s", message)
        raise WorkflowError(message)
    return _normalize_response(data)
