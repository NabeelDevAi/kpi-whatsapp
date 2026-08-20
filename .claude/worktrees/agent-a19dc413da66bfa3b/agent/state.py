"""LangGraph state schema (SRS §4.2.1 + user-approved additions)."""

from typing import Any, Optional

from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    # ── SRS §4.2.1 fields ──────────────────────────────────────────────
    phone_number: str
    incoming_message: str
    kpi_list_id: str                    # LIST_1 / LIST_2
    collected: dict[str, str]           # kpi_id -> value (loaded at turn start)
    pending: list[str]                  # kpi ids not yet collected
    extracted_this_turn: dict[str, str]
    case: str                           # CASE_1..CASE_4
    reply_text: str
    next_kpi_to_ask: Optional[str]
    error: Optional[str]

    # ── Skip / circle-back (FR-010 resolution) ─────────────────────────
    last_asked_kpi: Optional[str]
    reask_count: int
    skipped_kpis: list[str]
    pass_number: int

    # ── Language mirroring + tracing ───────────────────────────────────
    language: str                       # ur / roman_ur / en
    nodes_executed: list[str]
    node_traces: list[dict[str, Any]]   # [{node, duration_ms, state_delta}]
    llm_calls: list[dict[str, Any]]     # [{purpose, prompt, response, tokens, duration_ms}]
    llm_prompt: str                     # extraction call prompt (SRS §5.3)
    llm_response: str                   # extraction call raw response
    _turn_started: float                # time.monotonic() at turn start
