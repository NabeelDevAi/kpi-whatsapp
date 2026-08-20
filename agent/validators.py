"""Value validation for extracted KPI values (user-approved decision #8).

All KPIs are non-negative integer counts. Urdu (۰-۹) and Arabic-Indic (٠-٩)
digits are normalized to ASCII before parsing. Invalid values are discarded
so the agent re-asks instead of storing garbage.
"""

import re

_URDU_DIGITS = "۰۱۲۳۴۵۶۷۸۹"      # U+06F0..U+06F9 (Extended Arabic-Indic)
_ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"    # U+0660..U+0669 (Arabic-Indic)

_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate(_URDU_DIGITS)}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate(_ARABIC_DIGITS)})


def normalize_digits(text):
    """Convert Urdu/Arabic-Indic numerals in a string to ASCII digits."""
    return str(text).translate(_DIGIT_MAP)


def parse_non_negative_int(value):
    """Parse a KPI value into a non-negative int, or None if invalid.

    Accepts ints, numeric strings (any supported script), and tolerates
    thousands separators and surrounding whitespace. Rejects negatives,
    floats, and strings containing anything other than one number.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value >= 0 and value == int(value) else None

    text = normalize_digits(value).strip()
    text = text.replace(",", "").replace(" ", "")
    if re.fullmatch(r"\d+", text):
        return int(text)
    return None


def validate_extracted(values, allowed_kpi_ids):
    """Filter an LLM extraction dict down to valid {kpi_id: int} entries.

    Drops unknown KPI ids (hallucination guard) and unparseable values.
    Returned values are stored as strings per SRS §5.1.
    """
    clean = {}
    for kpi_id, raw in (values or {}).items():
        if kpi_id not in allowed_kpi_ids:
            continue
        parsed = parse_non_negative_int(raw)
        if parsed is not None:
            clean[kpi_id] = str(parsed)
    return clean
