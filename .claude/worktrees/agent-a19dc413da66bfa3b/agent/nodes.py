"""LangGraph node functions N1–N11 (SRS §4.2.2) plus routing functions.

Every node is wrapped by ``traced`` so the dashboard turn-trace view (FR-013)
gets per-node timing and the exact state delta each node produced.

Pending list derivation (FR-009 / AC-10 crash safety): ``pending`` is always
recomputed as *config order minus collected minus skipped*, so a crash between
saving a value and updating conversation state can never lose or duplicate
work — the DB ``values`` dict is the single source of truth.
"""

import json
import time
from functools import wraps

from django.utils import timezone

from webhook.models import ConversationState, KPISubmission, Status
from webhook.services import send_reply_to_external

from . import llm, prompts
from .kpi_config import KPI_LISTS, kpi_by_id, kpi_ids, kpi_items
from .validators import validate_extracted

CASE_1, CASE_2, CASE_3, CASE_4 = "CASE_1", "CASE_2", "CASE_3", "CASE_4"
ERROR_CASE = "ERROR"


def _jsonable(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def traced(node_id):
    """Record node execution order, duration, and state delta."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(state):
            started = time.monotonic()
            updates = fn(state) or {}
            duration_ms = int((time.monotonic() - started) * 1000)
            delta = {k: v for k, v in updates.items()
                     if k not in ("nodes_executed", "node_traces")}
            updates["nodes_executed"] = state.get("nodes_executed", []) + [node_id]
            updates["node_traces"] = state.get("node_traces", []) + [{
                "node": node_id,
                "duration_ms": duration_ms,
                "state_delta": _jsonable(delta),
            }]
            return updates
        return wrapper
    return decorator


def _kpi_list(state):
    return KPI_LISTS[state["kpi_list_id"]]


def _derive_pending(kpi_list, collected, skipped):
    return [k for k in kpi_ids(kpi_list)
            if k not in collected and k not in skipped]


def _category_of(kpi_list, kpi_id):
    item = kpi_by_id(kpi_list, kpi_id)
    header = kpi_by_id(kpi_list, item.get("category", "")) if item else None
    return header["name_ur"] if header else ""


def _named_values(kpi_list, values):
    return [{"kpi": kpi_by_id(kpi_list, k)["name_ur"], "value": v}
            for k, v in values.items() if kpi_by_id(kpi_list, k)]


def _summary_groups(kpi_list, values):
    """All KPIs grouped under their category headers (FR-008)."""
    groups, current = [], None
    for item in kpi_list["items"]:
        if item["type"] == "HEADER":
            current = {"category": item["name_ur"], "items": []}
            groups.append(current)
        else:
            current["items"].append({
                "kpi": item["name_ur"],
                "value": values.get(item["id"]),
            })
    return groups


def _compose_reply(state, facts, fallback_text):
    """LLM call 2: compose the reply in the user's language (decision #13)."""
    language = state.get("language", "ur")
    system_prompt = prompts.build_reply_prompt(language)
    user_message = prompts.build_reply_facts(facts)
    try:
        text, tokens, duration_ms = llm.call_text(system_prompt, user_message)
        call = {"purpose": "reply", "prompt": f"{system_prompt}\n\n{user_message}",
                "response": text, "tokens": tokens, "duration_ms": duration_ms}
        return (text.strip() or fallback_text), call
    except Exception as exc:
        call = {"purpose": "reply", "prompt": f"{system_prompt}\n\n{user_message}",
                "response": "", "tokens": None, "duration_ms": None,
                "error": str(exc)}
        return fallback_text, call


def _save_conversation_state(state, pending, last_asked):
    ConversationState.objects.filter(
        phone_number=state["phone_number"]
    ).update(
        pending_kpis=pending,
        last_asked_kpi=last_asked,
        reask_count=state.get("reask_count", 0),
        skipped_kpis=state.get("skipped_kpis", []),
        pass_number=state.get("pass_number", 1),
        last_language=state.get("language", "ur"),
        updated_at=timezone.now(),
    )


# ── N1: load_state ──────────────────────────────────────────────────────────

@traced("N1")
def load_state(state):
    submission = KPISubmission.objects.get(phone_number=state["phone_number"])
    conv = ConversationState.objects.get(phone_number=state["phone_number"])
    kpi_list = KPI_LISTS[submission.kpi_list_id]
    collected = submission.values or {}
    skipped = conv.skipped_kpis or []
    return {
        "kpi_list_id": submission.kpi_list_id,
        "collected": collected,
        "pending": _derive_pending(kpi_list, collected, skipped),
        "last_asked_kpi": conv.last_asked_kpi,
        "reask_count": conv.reask_count,
        "skipped_kpis": skipped,
        "pass_number": conv.pass_number,
        "language": conv.last_language or "ur",
    }


# ── N2: check_already_complete ──────────────────────────────────────────────

@traced("N2")
def check_already_complete(state):
    all_ids = kpi_ids(_kpi_list(state))
    if all(k in state["collected"] for k in all_ids):
        return {"case": CASE_4}
    return {}


def route_after_n2(state):
    return "complete" if state.get("case") == CASE_4 else "pending"


# ── N3: extract_kpis (LLM call 1) ───────────────────────────────────────────

@traced("N3")
def extract_kpis(state):
    kpi_list = _kpi_list(state)
    pending_items = [i for i in kpi_items(kpi_list) if i["id"] in state["pending"]]
    last_asked_item = (kpi_by_id(kpi_list, state["last_asked_kpi"])
                       if state.get("last_asked_kpi") else None)
    system_prompt = prompts.build_extraction_prompt(pending_items, last_asked_item)
    try:
        parsed, raw, tokens, duration_ms = llm.call_json(
            system_prompt, state["incoming_message"])
    except Exception as exc:
        return {
            "error": f"Extraction LLM call failed: {exc}",
            "extracted_this_turn": {},
            "llm_prompt": system_prompt,
            "llm_response": "",
            "llm_calls": state.get("llm_calls", []) + [{
                "purpose": "extraction", "prompt": system_prompt,
                "response": "", "tokens": None, "duration_ms": None,
                "error": str(exc),
            }],
            "reply_text": prompts.fallback_retry_message(state.get("language", "ur")),
        }

    extracted = validate_extracted(parsed.get("values"), set(state["pending"]))
    language = parsed.get("language")
    if language not in ("ur", "roman_ur", "en"):
        language = state.get("language", "ur")
    return {
        "extracted_this_turn": extracted,
        "language": language,
        "llm_prompt": system_prompt,
        "llm_response": raw,
        "llm_calls": state.get("llm_calls", []) + [{
            "purpose": "extraction", "prompt": system_prompt,
            "response": raw, "tokens": tokens, "duration_ms": duration_ms,
        }],
    }


# ── N4: decide_case ─────────────────────────────────────────────────────────

@traced("N4")
def decide_case(state):
    if state.get("error"):
        return {"case": ERROR_CASE}
    extracted = state["extracted_this_turn"]
    if not extracted:
        return {"case": CASE_3}
    if all(k in extracted for k in state["pending"]):
        return {"case": CASE_1}
    return {"case": CASE_2}


def route_after_n4(state):
    case = state["case"]
    if case == ERROR_CASE:
        return "error"
    return "no_data" if case == CASE_3 else "has_data"


# ── N5: save_extracted ──────────────────────────────────────────────────────

@traced("N5")
def save_extracted(state):
    """Write each extracted KPI to the DB immediately (FR-009 save timing)."""
    submission = KPISubmission.objects.get(phone_number=state["phone_number"])
    submission.values = {**submission.values, **state["extracted_this_turn"]}
    submission.save(update_fields=["values", "updated_at"])
    return {"collected": submission.values}


# ── N6: update_pending ──────────────────────────────────────────────────────

@traced("N6")
def update_pending(state):
    kpi_list = _kpi_list(state)
    skipped = list(state.get("skipped_kpis", []))
    pending = _derive_pending(kpi_list, state["collected"], skipped)
    return {"pending": pending}


# ── N7: check_complete ──────────────────────────────────────────────────────

@traced("N7")
def check_complete(state):
    return {}


def route_after_n7(state):
    all_ids = kpi_ids(_kpi_list(state))
    complete = all(k in state["collected"] for k in all_ids)
    return "complete" if complete else "pending"


# ── N8: build_summary_reply (submission complete) ───────────────────────────

@traced("N8")
def build_summary_reply(state):
    kpi_list = _kpi_list(state)
    now = timezone.now()
    KPISubmission.objects.filter(phone_number=state["phone_number"]).update(
        status=Status.COMPLETE, completed_at=now, updated_at=now)
    facts = {
        "saved": _named_values(kpi_list, state["extracted_this_turn"]),
        "summary": _summary_groups(kpi_list, state["collected"]),
        "submission_complete": True,
    }
    fallback = "\n".join(
        f'{g["category"]}: ' + ", ".join(f'{i["kpi"]} = {i["value"]}'
                                         for i in g["items"])
        for g in facts["summary"])
    reply, call = _compose_reply(state, facts, fallback)
    updates = {
        "reply_text": reply,
        "next_kpi_to_ask": None,
        "last_asked_kpi": None,
        "reask_count": 0,
        "llm_calls": state.get("llm_calls", []) + [call],
    }
    _save_conversation_state({**state, **updates}, pending=[], last_asked=None)
    return updates


# ── N9: ask_next_kpi (incl. FR-010 skip + circle-back) ──────────────────────

@traced("N9")
def ask_next_kpi(state):
    kpi_list = _kpi_list(state)
    pending = list(state["pending"])
    skipped = list(state.get("skipped_kpis", []))
    reask_count = state.get("reask_count", 0)
    pass_number = state.get("pass_number", 1)
    asked = state.get("last_asked_kpi")

    # FR-010: the previously-asked KPI went unanswered this turn.
    if asked and asked in pending:
        reask_count += 1
        if reask_count >= 2:  # asked + re-asked once -> defer it
            pending.remove(asked)
            skipped.append(asked)
            reask_count = 0
    elif asked:
        reask_count = 0  # it was answered (or no longer relevant)

    # Circle-back: first pass exhausted -> re-queue skipped KPIs once.
    # After pass 2 they are re-queued again but the submission simply stays
    # ACTIVE; the agent re-asks on any future message (user decision #6).
    if not pending and skipped:
        pending, skipped = skipped, []
        if pass_number == 1:
            pass_number = 2

    next_kpi = pending[0] if pending else None
    next_item = kpi_by_id(kpi_list, next_kpi) if next_kpi else None
    category_ur = _category_of(kpi_list, next_kpi) if next_kpi else ""

    facts = {
        "saved": _named_values(kpi_list, state.get("extracted_this_turn", {})),
        "no_data": state.get("case") == CASE_3,
        "ask": {"kpi": next_item["name_ur"], "category": category_ur}
               if next_item else None,
    }
    fallback = (prompts.fallback_ask_message(
        state.get("language", "ur"), category_ur, next_item["name_ur"])
        if next_item else prompts.fallback_retry_message(state.get("language", "ur")))
    reply, call = _compose_reply(state, facts, fallback)

    updates = {
        "reply_text": reply,
        "next_kpi_to_ask": next_kpi,
        "last_asked_kpi": next_kpi,
        "pending": pending,
        "skipped_kpis": skipped,
        "reask_count": reask_count,
        "pass_number": pass_number,
        "llm_calls": state.get("llm_calls", []) + [call],
    }
    _save_conversation_state({**state, **updates},
                             pending=pending, last_asked=next_kpi)
    return updates


# ── N11: case4_reply (already submitted) ────────────────────────────────────

@traced("N11")
def case4_reply(state):
    kpi_list = _kpi_list(state)
    submission = KPISubmission.objects.get(phone_number=state["phone_number"])
    facts = {
        "already_complete": True,
        "completed_at": (submission.completed_at.isoformat()
                         if submission.completed_at else None),
        "summary": _summary_groups(kpi_list, state["collected"]),
    }
    fallback = "Submission already complete."
    reply, call = _compose_reply(state, facts, fallback)
    return {
        "reply_text": reply,
        "llm_calls": state.get("llm_calls", []) + [call],
    }


# ── N10: send_reply ─────────────────────────────────────────────────────────

@traced("N10")
def send_reply(state):
    """FR-002 outbound delivery + AgentTurnLog persistence (SRS N10)."""
    from webhook.models import AgentTurnLog  # local to avoid cycles

    send_reply_to_external(state["phone_number"], state["reply_text"])

    conv = ConversationState.objects.get(phone_number=state["phone_number"])
    conv.turn_count += 1
    conv.save(update_fields=["turn_count", "updated_at"])

    started = state.get("_turn_started")
    duration_ms = (int((time.monotonic() - started) * 1000)
                   if started is not None else None)
    tokens = [c.get("tokens") for c in state.get("llm_calls", [])
              if c.get("tokens")]
    AgentTurnLog.objects.create(
        phone_number=state["phone_number"],
        turn_number=conv.turn_count,
        incoming_message=state["incoming_message"],
        case_detected=state.get("case", ""),
        extracted_kpis=state.get("extracted_this_turn", {}),
        llm_prompt=state.get("llm_prompt", ""),
        llm_response=state.get("llm_response", ""),
        llm_calls=state.get("llm_calls", []),
        llm_tokens_used=sum(tokens) if tokens else None,
        nodes_executed=state.get("nodes_executed", []) + ["N10"],
        node_traces=state.get("node_traces", []),
        reply_sent=state.get("reply_text", ""),
        duration_ms=duration_ms,
        error=state.get("error"),
    )
    return {}
