# enricher/enrich.py — per-lead enrichment.
#
# scan_site_fields() is the free, per-lead part (website scan + fields
# derivable from the sheet itself) - safe to run on every lead regardless of
# volume; this is what the pipeline driver calls for every row. enrich_one()
# adds the review lookup on top for a single lead, used for standalone/CLI
# runs that don't need the pipeline's priority-budget gating.

from .site_scan import scan_site
from .reviews import fetch_review_signals
from .wedge import call_volume_proxy, compute_primary_wedge, compute_personalization_hook, compute_research_status


def scan_site_fields(lead: dict) -> dict:
    website = (lead.get("website") or "").strip()
    clinic_type = lead.get("Type") or ""

    fields = scan_site(website, clinic_type)
    try:
        fields["call_volume_proxy"] = call_volume_proxy(lead.get("rating"), lead.get("review count"))
    except Exception:
        fields["call_volume_proxy"] = "unknown"
    fields["appointment_dependency"] = "yes"
    fields["decision_maker_role"] = ""
    fields["recent_news_hook"] = ""
    fields["brand_voice"] = ""
    fields["missed_call_evidence"] = ""
    fields["after_hours_gap"] = ""
    fields["review_themes"] = ""

    fields["primary_wedge"] = compute_primary_wedge(fields)
    fields["personalization_hook"] = compute_personalization_hook(fields)
    fields["research_status"] = compute_research_status(fields)
    return fields


def enrich_one(lead: dict) -> dict:
    fields = scan_site_fields(lead)
    review_fields = fetch_review_signals(lead.get("clinic") or "", lead.get("location") or "")
    fields.update(review_fields)

    fields["primary_wedge"] = compute_primary_wedge(fields)
    fields["personalization_hook"] = compute_personalization_hook(fields)
    fields["research_status"] = compute_research_status(fields)

    merged = dict(lead)
    merged.update(fields)
    return merged
