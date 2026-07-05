# enricher/qualify.py — decides which verified leads are worth enriching.
#
# Formalizes the manual tiering done earlier in this project: `smtp_blocked`
# usually means the verifier's probe got blocked (e.g. Outlook365/Spamhaus),
# not that the mailbox is bad, so those leads should still be enriched -
# just flagged for a manual re-check rather than trusted outright. Only
# genuinely dead addresses get dropped before any enrichment effort is spent.

DROP_REASONS = {"no_mx", "smtp_user_unknown", "disposable_domain", "bad_syntax", "empty_email"}


def _verification_tier(row: dict) -> str:
    status = row.get("status")
    reason = row.get("reason")
    if status == "valid":
        return "confirmed"
    if reason == "catch_all":
        return "catch_all_review"
    return "unverified_recover"  # unknown: smtp_blocked, smtp_unreachable, etc.


def qualify(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Splits verified rows into (kept, dropped). Kept rows get a
    verification_tier tag; dropped rows keep their status/reason so the
    audit trail explains exactly why each one was excluded."""
    kept, dropped = [], []
    for row in rows:
        if row.get("status") == "invalid" or row.get("reason") in DROP_REASONS:
            dropped.append(row)
        else:
            row["verification_tier"] = _verification_tier(row)
            kept.append(row)
    return kept, dropped
