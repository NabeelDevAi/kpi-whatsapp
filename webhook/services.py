"""Outbound reply delivery to the external system (FR-002)."""

import logging
import time

import requests
from django.conf import settings

from .models import HttpLog

logger = logging.getLogger(__name__)

RETRY_DELAY_SECONDS = 2


def send_reply_to_external(phone_number, message):
    """POST the reply to the external callback URL. 1 retry after 2s.

    On second failure logs the error and returns False (never raises) —
    per FR-002 the agent must not crash on delivery failure.
    """
    url = settings.EXTERNAL_CALLBACK_URL
    payload = {"phone_number": phone_number, "message": message}

    last_status, last_error = None, None
    for attempt in (1, 2):
        try:
            response = requests.post(url, json=payload, timeout=10)
            last_status = response.status_code
            if response.ok:
                HttpLog.objects.create(
                    direction=HttpLog.Direction.OUT, phone_number=phone_number,
                    url=url, payload=payload, status_code=response.status_code,
                )
                return True
            logger.warning("Callback returned %s (attempt %s)",
                           response.status_code, attempt)
        except requests.RequestException as exc:
            last_error = str(exc)
            logger.warning("Callback failed (attempt %s): %s", attempt, exc)
        if attempt == 1:
            time.sleep(RETRY_DELAY_SECONDS)

    # One log record on final failure — keeps the simulator showing one bubble
    HttpLog.objects.create(
        direction=HttpLog.Direction.OUT, phone_number=phone_number,
        url=url, payload=payload, status_code=last_status, error=last_error,
    )
    logger.error("Callback delivery failed after retry; reply dropped.")
    return False
