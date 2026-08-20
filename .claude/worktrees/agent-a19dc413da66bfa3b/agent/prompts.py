"""LLM prompt construction (FR-007) and trilingual fallback templates."""

import json

LANGUAGE_NAMES = {
    "ur": "Urdu written in Urdu (Arabic) script",
    "roman_ur": "Urdu written in Latin/Roman script (Roman Urdu)",
    "en": "English",
}


def build_extraction_prompt(pending_items, last_asked_item):
    """System prompt for the extraction call (LLM call 1).

    pending_items: list of KPI config dicts still pending (ordered).
    last_asked_item: KPI config dict the agent asked for last turn, or None.
    """
    kpi_lines = "\n".join(
        f'- id: "{item["id"]}" | Urdu name: {item["name_ur"]} | '
        f'English name: {item["name_en"]}'
        for item in pending_items
    )
    asked_note = ""
    if last_asked_item is not None:
        asked_note = (
            f'\nThe user was just asked for: "{last_asked_item["name_ur"]}" '
            f'({last_asked_item["name_en"]}, id: "{last_asked_item["id"]}"). '
            "A bare number in the message most likely answers this KPI."
        )

    return f"""You are a strict data-extraction engine for a KPI reporting system.
The user is a field reporter sending KPI counts in Urdu script, Roman Urdu, English, or a mix.

These KPIs are still PENDING (the only ones you may extract):
{kpi_lines}
{asked_note}

Rules:
1. Extract ONLY values explicitly stated in the message. NEVER invent, assume, or infer values. NEVER use placeholder or example values.
2. If a value is ambiguous or cannot be confidently mapped to exactly one pending KPI, DO NOT extract it.
3. Numbers may be written in Urdu/Arabic numerals (۵, ٥) or words ("paanch", "پانچ", "five") — convert them to ASCII digits.
4. A KPI id may appear at most once. Ignore values for KPIs not in the pending list.
5. Also detect the language of the user's message: "ur" (Urdu script), "roman_ur" (Urdu in Latin letters), or "en" (English). Mixed messages: pick the dominant language.

Respond with ONLY this JSON object:
{{"values": {{"<kpi_id>": "<number as string>", ...}}, "language": "ur|roman_ur|en"}}

If the message contains no extractable KPI values, return {{"values": {{}}, "language": "..."}}."""


def build_reply_prompt(language):
    """System prompt for the reply-composition call (LLM call 2)."""
    lang_name = LANGUAGE_NAMES.get(language, LANGUAGE_NAMES["ur"])
    script_rule = {
        "roman_ur": "CRITICAL: every sentence you write must use ONLY Latin "
                    "letters (Roman Urdu, e.g. 'mehfooz kar liya gaya hai'). "
                    "The ONLY Arabic-script text allowed is the KPI names "
                    "copied verbatim from the facts.",
        "en": "CRITICAL: every sentence you write must be in English. "
              "The ONLY non-English text allowed is the KPI names copied "
              "verbatim from the facts.",
        "ur": "Write everything in Urdu script.",
    }.get(language, "Write everything in Urdu script.")
    return f"""You compose short chat replies for a KPI data-collection assistant used by field reporters.

Write the reply in: {lang_name}.
{script_rule}
Always keep KPI names exactly as given (they are in Urdu script) — do not translate or alter them.
Be brief, polite, and clear. No emojis. Do not ask for anything other than what the facts instruct.
Cover ONLY the facts provided — do not add extra sections, repetition, or a summary unless the facts contain "summary".
You will receive a JSON object of facts describing what happened this turn. Compose ONE reply message covering exactly those facts:
- "saved": values just saved — acknowledge them briefly (name: value).
- "ask": the next KPI to request — ask for it by its Urdu name, mentioning its category.
- "summary": all collected values grouped by category — present a full confirmation summary, formatted as a clear list with category headings.
- "already_complete": true — tell the reporter their submission is already complete and show the summary with the completion timestamp.
- "no_data": true — the message had no usable data; gently explain you need the requested KPI.
Output ONLY the reply text, nothing else."""


def build_reply_facts(facts):
    """User message for the reply-composition call."""
    return json.dumps(facts, ensure_ascii=False, indent=2)


# ── Deterministic fallbacks (used when the LLM is unavailable) ──────────────

FALLBACK_RETRY = {
    "ur": "معذرت، نظام میں عارضی مسئلہ ہے۔ براہِ کرم تھوڑی دیر بعد دوبارہ پیغام بھیجیں۔",
    "roman_ur": "Maazrat, system mein aarzi masla hai. Barah-e-karam thori dair baad dobara message bhejein.",
    "en": "Sorry, there is a temporary system issue. Please try again in a moment.",
}

FALLBACK_ASK = {
    "ur": "براہِ کرم یہ بتائیں: {category} — {kpi}",
    "roman_ur": "Barah-e-karam yeh batayein: {category} — {kpi}",
    "en": "Please provide: {category} — {kpi}",
}


def fallback_retry_message(language):
    return FALLBACK_RETRY.get(language, FALLBACK_RETRY["ur"])


def fallback_ask_message(language, category_ur, kpi_ur):
    template = FALLBACK_ASK.get(language, FALLBACK_ASK["ur"])
    return template.format(category=category_ur, kpi=kpi_ur)
