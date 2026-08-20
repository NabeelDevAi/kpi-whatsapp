"""Monitoring dashboard views (SRS §6, FR-011..FR-014) + simulator + reset."""

import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from agent.kpi_config import KPI_LISTS, kpi_by_id, kpi_ids
from webhook.models import (AgentTurnLog, ConversationState, HttpLog,
                            KPISubmission)


def _pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


@login_required
def submissions(request):
    """FR-011: main submissions list."""
    status_filter = request.GET.get("status", "")
    qs = KPISubmission.objects.order_by("-updated_at")
    if status_filter in ("ACTIVE", "COMPLETE", "ABANDONED"):
        qs = qs.filter(status=status_filter)
    rows = []
    for sub in qs:
        kpi_list = KPI_LISTS.get(sub.kpi_list_id)
        total = len(kpi_ids(kpi_list)) if kpi_list else 0
        collected = len(sub.values or {})
        pct = int(collected / total * 100) if total else 0
        rows.append({
            "sub": sub,
            "list_name": kpi_list["name"] if kpi_list else sub.kpi_list_id,
            "collected": collected,
            "total": total,
            "pct": pct,
        })

    all_subs = KPISubmission.objects.all()
    total_count = all_subs.count()
    active_count = all_subs.filter(status="ACTIVE").count()
    complete_count = all_subs.filter(status="COMPLETE").count()

    return render(request, "dashboard/submissions.html", {
        "rows": rows,
        "status_filter": status_filter,
        "total_count": total_count,
        "active_count": active_count,
        "complete_count": complete_count,
    })


@login_required
def submission_detail(request, phone_number):
    """FR-012: full KPI table + chronological turn logs."""
    sub = get_object_or_404(KPISubmission, phone_number=phone_number)
    conv = ConversationState.objects.filter(phone_number=phone_number).first()
    kpi_list = KPI_LISTS.get(sub.kpi_list_id)
    skipped = set(conv.skipped_kpis or []) if conv else set()

    groups, current = [], None
    for item in kpi_list["items"]:
        if item["type"] == "HEADER":
            current = {"category": item, "items": []}
            groups.append(current)
        else:
            value = (sub.values or {}).get(item["id"])
            state = ("collected" if value is not None
                     else "skipped" if item["id"] in skipped else "pending")
            current["items"].append({"item": item, "value": value,
                                     "state": state})

    turns = (AgentTurnLog.objects.filter(phone_number=phone_number)
             .order_by("created_at"))
    turn_rows = [{"turn": t,
                  "extracted_pretty": _pretty(t.extracted_kpis),
                  "nodes": " → ".join(t.nodes_executed or [])}
                 for t in turns]
    return render(request, "dashboard/submission_detail.html", {
        "sub": sub, "conv": conv, "groups": groups, "turn_rows": turn_rows,
        "list_name": kpi_list["name"] if kpi_list else sub.kpi_list_id})


@login_required
def turn_detail(request, turn_id):
    """FR-013: deep-dive into a single agent turn."""
    turn = get_object_or_404(AgentTurnLog, pk=turn_id)
    traces = [{"node": t.get("node"),
               "duration_ms": t.get("duration_ms"),
               "delta_pretty": _pretty(t.get("state_delta", {}))}
              for t in (turn.node_traces or [])]
    calls = [{"purpose": c.get("purpose"),
              "tokens": c.get("tokens"),
              "duration_ms": c.get("duration_ms"),
              "error": c.get("error"),
              "prompt": c.get("prompt", ""),
              "response": c.get("response", "")}
             for c in (turn.llm_calls or [])]
    return render(request, "dashboard/turn_detail.html", {
        "turn": turn, "traces": traces, "calls": calls,
        "extracted_pretty": _pretty(turn.extracted_kpis),
        "nodes": " → ".join(turn.nodes_executed or [])})


@login_required
def http_log(request):
    """FR-014: raw request/response log, auto-refreshing."""
    logs = HttpLog.objects.all()[:200]
    rows = [{"log": l, "payload_pretty": _pretty(l.payload)} for l in logs]
    return render(request, "dashboard/log.html", {"rows": rows})


@login_required
def simulator(request):
    """Chat tester: drives the real webhook + callback round trip."""
    phones = [{"phone": p, "list_name": KPI_LISTS[lid]["name"]}
              for p, lid in settings.PHONE_KPI_MAPPING.items()]
    return render(request, "dashboard/simulator.html", {"phones": phones})


@login_required
def simulator_poll(request):
    """JSON feed of outbound replies for the simulator chat window."""
    phone = request.GET.get("phone", "")
    after_id = int(request.GET.get("after_id", 0) or 0)
    replies = (HttpLog.objects
               .filter(direction=HttpLog.Direction.OUT, phone_number=phone,
                       id__gt=after_id)
               .order_by("id"))
    return JsonResponse({"replies": [
        {"id": r.id, "message": (r.payload or {}).get("message", ""),
         "created_at": r.created_at.strftime("%H:%M:%S")}
        for r in replies]})


@login_required
@require_POST
def reset_submission(request, phone_number):
    """User decision #4: wipe a phone number's data for repeat testing."""
    KPISubmission.objects.filter(phone_number=phone_number).delete()
    ConversationState.objects.filter(phone_number=phone_number).delete()
    AgentTurnLog.objects.filter(phone_number=phone_number).delete()
    HttpLog.objects.filter(phone_number=phone_number).delete()
    messages.success(request, f"Submission for {phone_number} has been reset.")
    return redirect("dashboard:submissions")
