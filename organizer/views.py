import json
import logging
import threading
import time
from datetime import date, time as dtime

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .demo_scenarios import scenarios_for_page
from .evaluation import HUMAN_HELP, MEASURE_HELP, SETTINGS_HELP, chart, table_rows
from .models import ExtractionMeasure, PartyRequest
from .services import GAME_LISTS, WorkflowError, build_workflow_request, call_workflow
from .vocabulary import game_labels, get_vocabulary, search_games

logger = logging.getLogger(__name__)

def _duration_label(minutes):
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest:02d}" if rest else f"{hours} h"


@require_GET
def index(request):
    # Ancien lien « Voir le résultat » (?result=<id>) : le résultat a maintenant sa propre page.
    result_id = request.GET.get("result", "")
    if result_id.isdigit():
        return redirect("organizer:result", pk=int(result_id))
    # « Relancer » une demande archivée : on préremplit le formulaire.
    prefill = None
    from_id = request.GET.get("from")
    if from_id and from_id.isdigit() and request.user.is_authenticated:
        archived = PartyRequest.objects.filter(pk=from_id).first()
        if archived:
            prefill = archived.request_payload
    url = settings.N8N_WEBHOOK_URL
    vocab = get_vocabulary()
    return render(request, "organizer/index.html", {
        "is_mock": not url or url == "mock",
        "is_demo_catalog": not settings.SUPABASE_DB_URL,
        "max_text_length": settings.MAX_TEXT_LENGTH,
        "vocabulary": {k: [{"value": v, "label": lab} for v, lab in items] for k, items in vocab.items()},
        "prefill": prefill,
        "demo_scenarios": scenarios_for_page() if settings.DEMO_SCENARIOS_ENABLED else None,
    })


@require_GET
def games_search(request):
    """Autocomplétion des noms de jeux (table games de Supabase, ou catalogue de démo)."""
    try:
        results = search_games(request.GET.get("q", ""))
    except Exception:
        logger.exception("Recherche de jeux impossible")
        return JsonResponse({"results": [], "error": "Recherche indisponible pour le moment."}, status=503)
    return JsonResponse({"results": results})


def _archive(payload):
    party = payload["party"]
    players = payload["players"]
    texts = [p.get("text") or "" for p in players] + [party.get("organizer_note") or ""]
    chosen = [g["name"] for p in players for key in GAME_LISTS for g in p["player_info"].get(key, [])]
    return PartyRequest.objects.create(
        party_id=party["party_id"],
        party_date=date.fromisoformat(party["date"]),
        start_time=dtime.fromisoformat(party["start_time"]) if party.get("start_time") else None,
        end_time=dtime.fromisoformat(party["end_time"]) if party.get("end_time") else None,
        player_count=len(players),
        nicknames=", ".join(p["nickname"] for p in players)[:600],
        search_text="\n".join(t for t in texts + chosen if t),
        request_payload=payload,
    )


# Demandes lancées depuis ce navigateur : seules celles-ci sont lisibles sans être connecté.
SESSION_KEY = "party_requests"
SESSION_MAX = 20


def _remember(request, record):
    ids = [i for i in request.session.get(SESSION_KEY, []) if i != record.pk]
    request.session[SESSION_KEY] = (ids + [record.pk])[-SESSION_MAX:]


def _status_payload(record):
    """État d'une demande, au format lu par le JavaScript (formulaire et bandeau)."""
    data = {"archive_id": record.pk, "status": record.status, "request": record.request_payload}
    if record.status == PartyRequest.Status.SUCCESS:
        data["response"] = record.response_payload
    elif record.status == PartyRequest.Status.ERROR:
        data["errors"] = [record.error_message or "Erreur inattendue."]
    elif record.status == PartyRequest.Status.CANCELLED:
        data["message"] = record.error_message
    return data


def run_workflow(record_id):
    """Appelle n8n pour une demande archivée et enregistre la réponse (ou l'erreur).

    Tourne dans un thread en arrière-plan quand WORKFLOW_ASYNC est actif.
    """
    started = time.monotonic()
    try:
        record = PartyRequest.objects.get(pk=record_id)
        fields = {}
        try:
            response = call_workflow(record.request_payload)
        except WorkflowError as exc:
            fields.update(status=PartyRequest.Status.ERROR, error_message=str(exc))
        else:
            fields.update(status=PartyRequest.Status.SUCCESS, error_message="", response_payload=response,
                          game_names=PartyRequest.extract_game_names(response))
        fields["duration_ms"] = int((time.monotonic() - started) * 1000)
        # Mise à jour conditionnelle : une demande annulée pendant l'appel le reste.
        rows = PartyRequest.objects.filter(pk=record_id).exclude(status=PartyRequest.Status.CANCELLED)
        if not rows.update(**fields):
            # Annulée entre-temps : on garde quand même la réponse n8n, pour information dans l'archive.
            fields.pop("status")
            fields.pop("error_message")
            PartyRequest.objects.filter(pk=record_id).update(**fields)
    except Exception:
        logger.exception("Échec du traitement de la demande %s", record_id)
        PartyRequest.objects.filter(pk=record_id, status=PartyRequest.Status.PENDING).update(
            status=PartyRequest.Status.ERROR, error_message="Erreur inattendue pendant l'appel au workflow.")


def _run_in_background(record_id):
    def target():
        try:
            run_workflow(record_id)
        finally:
            connection.close()  # connexion base propre au thread : on la rend
    threading.Thread(target=target, name=f"workflow-{record_id}", daemon=True).start()


@require_POST
def plan(request):
    """Reçoit la saisie, la valide, l'archive et lance l'appel à n8n.

    En mode asynchrone (par défaut), répond tout de suite avec le statut « pending » ;
    le navigateur interroge ensuite plan_status jusqu'à la réponse.
    """
    try:
        data = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"errors": ["Requête illisible."]}, status=400)

    result = build_workflow_request(data)
    if result.errors:
        return JsonResponse({"errors": result.errors}, status=400)

    record = _archive(result.payload)
    _remember(request, record)
    if settings.WORKFLOW_ASYNC:
        # Le thread démarre une fois la demande bien enregistrée en base.
        transaction.on_commit(lambda: _run_in_background(record.pk))
        return JsonResponse(_status_payload(record), status=202)

    run_workflow(record.pk)
    record.refresh_from_db()
    status = 502 if record.status == PartyRequest.Status.ERROR else 200
    return JsonResponse(_status_payload(record), status=status)


@require_GET
def plan_status(request, pk):
    """État d'une demande (interrogé toutes les 3 s par le navigateur)."""
    if not request.user.is_authenticated and pk not in request.session.get(SESSION_KEY, []):
        raise Http404
    PartyRequest.expire_stale()
    record = get_object_or_404(PartyRequest, pk=pk)
    return JsonResponse(_status_payload(record))


def _can_follow(request, pk):
    """Demande lancée depuis ce navigateur, ou membre de l'équipe connecté."""
    return request.user.is_authenticated or pk in request.session.get(SESSION_KEY, [])


@require_GET
def party_result(request, pk):
    """Page d'une soirée lancée : dés 3D pendant la préparation, puis propositions et JSON."""
    if not _can_follow(request, pk):
        raise Http404
    PartyRequest.expire_stale()
    record = get_object_or_404(PartyRequest, pk=pk)
    return render(request, "organizer/result.html", {
        "record": record,
        "game_labels": game_labels(),
        "is_mock": not settings.N8N_WEBHOOK_URL or settings.N8N_WEBHOOK_URL == "mock",
    })


@require_POST
def plan_cancel(request, pk):
    """Annule une demande en cours depuis la pastille de l'en-tête (même navigateur ou équipe).

    Le workflow n8n continue de tourner ; seule la demande passe au statut « annulée ».
    """
    if not request.user.is_authenticated and pk not in request.session.get(SESSION_KEY, []):
        raise Http404
    record = get_object_or_404(PartyRequest, pk=pk)
    cancelled = record.cancel()
    return JsonResponse(_status_payload(record), status=200 if cancelled else 409)


@login_required
@require_POST
def archive_cancel(request, pk):
    """Bouton « Annuler » de l'archive, réservé à l'équipe connectée."""
    get_object_or_404(PartyRequest, pk=pk).cancel()
    back = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        back = reverse("organizer:archive_detail", args=[pk])
    return redirect(back)


@login_required
@require_GET
def archive(request):
    """Liste des demandes archivées, avec recherche et filtres."""
    PartyRequest.expire_stale()
    qs = PartyRequest.objects.all()
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    date_from = request.GET.get("from", "")
    date_to = request.GET.get("to", "")
    if q:
        qs = qs.filter(Q(nicknames__icontains=q) | Q(game_names__icontains=q) | Q(search_text__icontains=q))
    if status in PartyRequest.Status.values:
        qs = qs.filter(status=status)
    try:
        if date_from:
            qs = qs.filter(party_date__gte=date.fromisoformat(date_from))
        if date_to:
            qs = qs.filter(party_date__lte=date.fromisoformat(date_to))
    except ValueError:
        pass
    page = Paginator(qs, settings.ARCHIVE_PAGE_SIZE).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    # Numéros de pages à afficher : début, fin et voisins de la page courante (« … » entre les deux).
    page_range = page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
    return render(request, "organizer/archive.html", {
        "page": page,
        "q": q,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
        "statuses": PartyRequest.Status.choices,
        "querystring": params.urlencode(),
        "page_range": page_range,
        "ellipsis": Paginator.ELLIPSIS,
        "total": page.paginator.count,
    })


@login_required
@require_GET
def archive_detail(request, pk):
    PartyRequest.expire_stale()
    record = get_object_or_404(PartyRequest, pk=pk)
    vocab = get_vocabulary()
    labels = {field: dict(items) for field, items in vocab.items()}
    labels["preferred_types"] = labels.get("types", {})
    labels["preferred_themes"] = labels.get("themes", {})
    return render(request, "organizer/archive_detail.html", {
        "record": record,
        "game_labels": game_labels(vocab),
        "duration_label": _duration_label(record.total_duration_min) if record.total_duration_min else None,
        "players": [_player_summary(p, labels) for p in record.players],
        "ai_cost": _ai_cost(record.response_payload),
    })


def _ai_cost(response):
    """Coût IA calculé par le workflow (metrics.ai_cost), ou None pour les anciennes soirées.

    Le site ne recalcule rien : il affiche les montants et les tokens tels que n8n les a calculés.
    """
    metrics = (response or {}).get("metrics") if isinstance(response, dict) else None
    cost = metrics.get("ai_cost") if isinstance(metrics, dict) else None
    if not isinstance(cost, dict) or cost.get("total_usd") is None:
        return None
    calls = [call for call in cost.get("calls") or [] if isinstance(call, dict)]
    return {**cost, "calls": calls}


PLAYER_INFO_LABELS = [
    ("age", "Âge"), ("experience", "Expérience"), ("preferred_mode", "Mode"), ("preferred_types", "Types"),
    ("preferred_themes", "Thèmes"), ("complexity", "Complexité"), ("luck", "Hasard"),
    ("max_game_duration_min", "Durée max par jeu (min)"), ("owned_games", "Possède"),
    ("games_to_replay", "À rejouer"), ("games_to_try", "À essayer"), ("games_to_avoid", "À éviter"),
]


def _player_summary(player, labels):
    """Préférences lisibles d'un joueur archivé (libellés français, valeurs vides masquées)."""
    info = player.get("player_info") or {}
    details = []
    for key, label in PLAYER_INFO_LABELS:
        value = info.get(key)
        if value in (None, [], ""):
            continue
        if isinstance(value, list):
            shown = ", ".join(v["name"] if isinstance(v, dict) else labels.get(key, {}).get(v, v) for v in value)
        else:
            shown = labels.get(key, {}).get(value, value)
        details.append((label, shown))
    return {"nickname": player.get("nickname"), "text": player.get("text"), "details": details}


@login_required
@require_GET
def reliability(request):
    """Évolution de la fiabilité de l'extraction des profils (mesure E1), réservée à l'équipe."""
    measures = list(ExtractionMeasure.objects.all())
    return render(request, "organizer/reliability.html", {
        "measures": measures,
        "chart": chart(measures) if measures else None,
        "rows": table_rows(measures),
        "has_old": any(m.ground_truth == "old" for m in measures),
        "measure_help": MEASURE_HELP, "human_help": HUMAN_HELP, "settings_help": SETTINGS_HELP,
    })
