import json
import time
from datetime import date, time as dtime

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from .models import PartyRequest
from .services import WorkflowError, build_workflow_request, call_workflow

MODE_LABELS = [
    ("A", "Un texte par joueur"),
    ("B", "Un texte pour tous (organisateur)"),
    ("A+B", "Les deux"),
]


def _duration_label(minutes):
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest:02d}" if rest else f"{hours} h"


@require_GET
def index(request):
    durations = [
        {"minutes": m, "label": _duration_label(m), "selected": m == settings.PARTY_DEFAULT_DURATION}
        for m in settings.PARTY_DURATION_OPTIONS
    ]
    # « Relancer » une demande archivée : on préremplit le formulaire.
    prefill = None
    from_id = request.GET.get("from")
    if from_id and from_id.isdigit() and request.user.is_authenticated:
        archived = PartyRequest.objects.filter(pk=from_id).first()
        if archived:
            prefill = archived.request_payload
    url = settings.N8N_WEBHOOK_URL
    return render(request, "organizer/index.html", {
        "durations": durations,
        "is_mock": not url or url == "mock",
        "max_text_length": settings.MAX_TEXT_LENGTH,
        "input_modes": [m for m in MODE_LABELS if m[0] in settings.ENABLED_INPUT_MODES],
        "prefill": prefill,
    })


def _archive(payload):
    party = payload["party"]
    players = payload["players"]
    texts = [p.get("text") or "" for p in players] + [payload.get("organizer_text") or ""]
    return PartyRequest.objects.create(
        party_id=party["party_id"],
        party_date=date.fromisoformat(party["date"]),
        start_time=dtime.fromisoformat(party["start_time"]) if party.get("start_time") else None,
        total_duration_min=party["total_duration_min"],
        input_mode=payload["input_mode"],
        player_count=len(players),
        nicknames=", ".join(p["nickname"] for p in players)[:600],
        search_text="\n".join(t for t in texts if t),
        request_payload=payload,
    )


@require_POST
def plan(request):
    """Reçoit la saisie, la valide, l'archive, appelle n8n et archive la réponse."""
    try:
        data = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"errors": ["Requête illisible."]}, status=400)

    result = build_workflow_request(data)
    if result.errors:
        return JsonResponse({"errors": result.errors}, status=400)

    record = _archive(result.payload)
    started = time.monotonic()
    try:
        response = call_workflow(result.payload)
    except WorkflowError as exc:
        record.status = PartyRequest.Status.ERROR
        record.error_message = str(exc)
        record.duration_ms = int((time.monotonic() - started) * 1000)
        record.save(update_fields=["status", "error_message", "duration_ms"])
        return JsonResponse({"errors": [str(exc)], "request": result.payload}, status=502)

    record.status = PartyRequest.Status.SUCCESS
    record.response_payload = response
    record.game_names = PartyRequest.extract_game_names(response)
    record.duration_ms = int((time.monotonic() - started) * 1000)
    record.save(update_fields=["status", "response_payload", "game_names", "duration_ms"])
    return JsonResponse({"request": result.payload, "response": response, "archive_id": record.pk})


@login_required
@require_GET
def archive(request):
    """Liste des demandes archivées, avec recherche et filtres."""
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
    return render(request, "organizer/archive.html", {
        "page": page,
        "q": q,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
        "statuses": PartyRequest.Status.choices,
        "querystring": params.urlencode(),
        "total": qs.count(),
    })


@login_required
@require_GET
def archive_detail(request, pk):
    record = get_object_or_404(PartyRequest, pk=pk)
    return render(request, "organizer/archive_detail.html", {
        "record": record,
        "duration_label": _duration_label(record.total_duration_min),
    })
