import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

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
    url = settings.N8N_WEBHOOK_URL
    return render(request, "organizer/index.html", {
        "durations": durations,
        "is_mock": not url or url == "mock",
        "max_text_length": settings.MAX_TEXT_LENGTH,
        "input_modes": [m for m in MODE_LABELS if m[0] in settings.ENABLED_INPUT_MODES],
    })


@require_POST
def plan(request):
    """Reçoit la saisie du formulaire, la valide, appelle n8n et renvoie le résultat."""
    try:
        data = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"errors": ["Requête illisible."]}, status=400)

    result = build_workflow_request(data)
    if result.errors:
        return JsonResponse({"errors": result.errors}, status=400)

    try:
        response = call_workflow(result.payload)
    except WorkflowError as exc:
        return JsonResponse({"errors": [str(exc)], "request": result.payload}, status=502)

    return JsonResponse({"request": result.payload, "response": response})
