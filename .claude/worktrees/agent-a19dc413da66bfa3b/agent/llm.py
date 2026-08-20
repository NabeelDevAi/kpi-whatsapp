"""OpenAI client wrapper with call logging (SRS §3.5, FR-007).

Both call sites (extraction, reply composition) go through here so every
prompt/response/token-count lands in the turn trace. Tests patch
``call_json`` / ``call_text`` directly.
"""

import json
import time

from django.conf import settings
from openai import OpenAI

_client = None


def get_client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


def _chat(system_prompt, user_message, json_mode):
    started = time.monotonic()
    response = get_client().chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        response_format={"type": "json_object"} if json_mode else {"type": "text"},
    )
    duration_ms = int((time.monotonic() - started) * 1000)
    text = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else None
    return text, tokens, duration_ms


def call_json(system_prompt, user_message):
    """JSON-mode chat call. Returns (parsed_dict, raw_text, tokens, duration_ms).

    Raises on API failure; raises ValueError on unparseable JSON.
    """
    text, tokens, duration_ms = _chat(system_prompt, user_message, json_mode=True)
    return json.loads(text), text, tokens, duration_ms


def call_text(system_prompt, user_message):
    """Plain-text chat call. Returns (text, tokens, duration_ms)."""
    return _chat(system_prompt, user_message, json_mode=False)
