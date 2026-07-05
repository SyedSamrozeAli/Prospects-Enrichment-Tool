# enricher/dedupe.py — collapses duplicate lead rows.
#
# Two passes: first groups by normalized email (catches literal duplicate
# contact rows, the most common case in a large raw upload), then groups
# whatever remains by clinic name (catches the "same clinic, two different
# staff emails, only one row has the manual research columns filled in"
# case, e.g. ActiveMed). Either pass merges by taking whichever row has the
# non-blank value per column, so no manual work gets lost; a genuine email
# conflict (two different real emails for the same clinic) keeps both - the
# first as `email`, the second recorded in a new `alt_email` column.

from collections import defaultdict

BLANK = (None, "", "None")


def merge_group(rows: list[dict]) -> dict:
    merged = dict(rows[0])
    for row in rows[1:]:
        for key, value in row.items():
            if value in BLANK:
                continue
            current = merged.get(key)
            if current in BLANK:
                merged[key] = value
            elif key == "email" and str(current) != str(value):
                merged["alt_email"] = value
    return merged


def _group_and_merge(leads: list[dict], key_fn) -> list[dict]:
    groups = defaultdict(list)
    order = []
    for i, lead in enumerate(leads):
        key = key_fn(lead)
        # blank keys must never collide with each other - keep each as its own group
        if not key:
            key = f"__no_key_{i}"
        if key not in groups:
            order.append(key)
        groups[key].append(lead)
    return [merge_group(groups[key]) for key in order]


def dedupe(leads: list[dict]) -> list[dict]:
    by_email = _group_and_merge(leads, lambda lead: (lead.get("email") or "").strip().lower())
    by_clinic = _group_and_merge(by_email, lambda lead: (lead.get("clinic") or "").strip())
    return by_clinic
