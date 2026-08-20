"""Webhook receiver (FR-001) and simulator callback endpoint."""

import json
import logging

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from agent.kpi_config import KPI_LISTS, kpi_ids
from agent.graph import run_agent_turn

from .models import ConversationState, HttpLog, KPISubmission

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def incoming_webhook(request):
    """FR-001: POST /api/webhook/incoming/ with {phone_number, message}."""
    try:
        payload = json.loads(request.body)
        phone_number = payload["phone_number"]
        message = payload["message"]
        if not isinstance(phone_number, str) or not isinstance(message, str) \
                or not phone_number.strip() or not message.strip():
            raise ValueError
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Invalid payload"}, status=400)

    phone_number = phone_number.strip()
    list_id = settings.PHONE_KPI_MAPPING.get(phone_number)
    if list_id is None:
        HttpLog.objects.create(
            direction=HttpLog.Direction.IN, phone_number=phone_number,
            url=request.path, payload={"phone_number": phone_number,
                                       "message": message},
            status_code=400, error="Phone number not registered")
        return JsonResponse({"error": "Phone number not registered"}, status=400)

    HttpLog.objects.create(
        direction=HttpLog.Direction.IN, phone_number=phone_number,
        url=request.path,
        payload={"phone_number": phone_number, "message": message},
        status_code=200)

    # FR-009: initialise session records on first message.
    KPISubmission.objects.get_or_create(
        phone_number=phone_number,
        defaults={"kpi_list_id": list_id, "values": {}})
    ConversationState.objects.get_or_create(
        phone_number=phone_number,
        defaults={"pending_kpis": kpi_ids(KPI_LISTS[list_id])})

    # Fully synchronous for the POC (user decision #2). Agent failures are
    # logged but still ACK with 200 per SRS §3.2 — the external system's
    # delivery succeeded even if processing did not.
    try:
        run_agent_turn(phone_number, message)
    except Exception:
        logger.exception("Agent turn failed for %s", phone_number)

    return JsonResponse({"status": "received"})


@csrf_exempt
@require_POST
def simulator_callback(request):
    """Stand-in for the external system's callback API during development.

    The outbound HttpLog row written by services.send_reply_to_external is
    the record the simulator polls; this endpoint only needs to accept."""
    return JsonResponse({"status": "ok"})
