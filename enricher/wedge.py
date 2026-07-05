import datetime
import re

_MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

MANUAL_ONLY_FIELDS = [
    "decision_maker_role", "recent_news_hook", "brand_voice",
    "missed_call_evidence", "after_hours_gap", "review_themes",
]


def parse_review_count(raw) -> float | None:
    """Handles plain ints, 'A-B' ranges, '501+', and the Excel-mangled
    'Jan-50' form (originally '1-50', auto-converted to a date by Excel).
    openpyxl returns numeric cells as int/float rather than str. A range like
    '1-50' that Excel auto-converted to a date (e.g. datetime(1950, 1, 1)) is
    recovered from month=first number, (year % 100)=second number."""
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, (datetime.datetime, datetime.date)):
        return (raw.month + (raw.year % 100)) / 2
    s = (raw or "").strip()
    if not s:
        return None

    if re.fullmatch(r"\d+", s):
        return float(s)

    m = re.fullmatch(r"(\d+)\+", s)
    if m:
        return float(m.group(1))

    m = re.fullmatch(r"(\d+)-(\d+)", s)
    if m:
        return (int(m.group(1)) + int(m.group(2))) / 2

    m = re.fullmatch(r"([A-Za-z]{3})-(\d+)", s)
    if m and m.group(1).lower() in _MONTH_MAP:
        month_num = _MONTH_MAP[m.group(1).lower()]
        return (month_num + int(m.group(2))) / 2

    return None


def call_volume_proxy(rating: str, review_count: str) -> str:
    try:
        rating_val = float(rating) if rating else None
    except ValueError:
        rating_val = None
    review_val = parse_review_count(review_count)

    if rating_val is None or review_val is None:
        return "unknown"
    if rating_val >= 4.5 and review_val >= 100:
        return "high"
    if rating_val >= 4.0 and review_val >= 20:
        return "medium"
    return "low"


def compute_primary_wedge(fields: dict) -> str:
    if fields.get("missed_call_evidence"):
        return "missed_calls"
    if fields.get("booking_method") == "phone_only":
        return "phone_only_booking"
    if fields.get("after_hours_gap") == "yes":
        return "after_hours"
    return "no_show_reschedule"


def compute_personalization_hook(fields: dict) -> str:
    if fields.get("recent_news_hook"):
        return fields["recent_news_hook"]
    if fields.get("signature_service"):
        return f"their {fields['signature_service']} services"
    if fields.get("languages") and "," in fields["languages"]:
        return f"serving patients in {fields['languages']}"
    return ""


def compute_research_status(fields: dict) -> str:
    missing = [f for f in MANUAL_ONLY_FIELDS if not fields.get(f)]
    return "needs_manual" if missing else "auto_complete"
