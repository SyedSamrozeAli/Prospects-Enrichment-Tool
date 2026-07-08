# enricher/pipeline_driver.py — orchestrates the enrichment sequence (and,
# for the full pipeline, verification + qualification first) behind the
# same on_progress / should_cancel / on_phase callback contract
# verifier.engine.run_batch already uses, so the web UI can poll any of the
# three jobs (verify/enrich/pipeline) with one shared mechanism.
#
# Progress is scoped per phase (completed/total reset at the start of each
# phase) rather than as one continuous 0-100% arc across the whole run,
# since phases operate on different item counts (e.g. "website_find" only
# touches rows with a blank website, "priority_reviews" only touches the
# priority subset) - mirrors how verifier.engine already resets progress
# between its own pass1/pass2 phases.

import concurrent.futures
from concurrent.futures import ThreadPoolExecutor

from enricher import config
from enricher.dedupe import dedupe
from enricher.website_finder import find_website
from enricher.reviews import fetch_review_signals
from enricher.wedge import (
    parse_review_count,
    compute_primary_wedge,
    compute_personalization_hook,
    compute_research_status,
)
from enricher.enrich import scan_site_fields
from enricher.qualify import qualify
from verifier.engine import run_batch as verify_run_batch


# Hard ceiling on how long the batch waits for any single item. Workers do
# their own internal timeout budgeting (site_scan's page.goto/page timeouts,
# reviews.py's per-call urlopen timeouts up to 90s for the Apify fallback),
# but a wedged browser process or a stalled syscall can still hang past those
# - without an outer bound here, ThreadPoolExecutor's default blocking
# shutdown waits on that one thread forever and the whole phase (and its
# progress bar) freezes for good instead of just failing that one item.
_ITEM_TIMEOUT_S = 150


def _run_concurrent(items, worker_fn, on_progress, should_cancel):
    """Runs worker_fn(item) for each item, phase-scoped progress (0..len(items))."""
    total = len(items)
    completed = 0
    executor = ThreadPoolExecutor(max_workers=config.get("max_workers"))
    try:
        futures = {}
        for item in items:
            if should_cancel and should_cancel():
                break
            futures[executor.submit(worker_fn, item)] = item

        pending = set(futures)
        while pending:
            done, pending = concurrent.futures.wait(
                pending, timeout=_ITEM_TIMEOUT_S,
                return_when=concurrent.futures.FIRST_COMPLETED,
            )
            if not done:
                # Nothing finished within the budget - treat the rest as
                # wedged so progress/completion aren't blocked forever.
                for future in pending:
                    item = futures[future]
                    item["notes"] = "enrich_failed: timeout"
                    completed += 1
                    if on_progress:
                        on_progress(completed, total, item)
                break
            for future in done:
                item = futures[future]
                try:
                    future.result()
                except Exception as exc:
                    item["notes"] = f"enrich_failed: {exc.__class__.__name__}"
                completed += 1
                if on_progress:
                    on_progress(completed, total, item)
    finally:
        executor.shutdown(wait=False)


def _website_find_worker(row: dict) -> None:
    if (row.get("website") or "").strip():
        return
    website = find_website(row.get("clinic") or "", row.get("location") or "")
    if website:
        row["website"] = website


def _site_scan_worker(row: dict) -> None:
    fields = scan_site_fields(row)
    row.update(fields)


def _review_worker(row: dict) -> None:
    review_fields = fetch_review_signals(row.get("clinic") or "", row.get("location") or "")
    row.update(review_fields)
    row["primary_wedge"] = compute_primary_wedge(row)
    row["personalization_hook"] = compute_personalization_hook(row)
    row["research_status"] = compute_research_status(row)


def _score(row: dict) -> float:
    try:
        rating = float(row.get("rating") or 0)
    except (TypeError, ValueError):
        rating = 0
    review_val = parse_review_count(row.get("review count")) or 0
    return rating * review_val


def select_priority_leads(rows: list[dict], count: int) -> list[dict]:
    """Ranks by (rating x review-count) and takes the top `count` unique
    clinics - deliberately not gated by wedge/call_volume_proxy (unlike
    refresh_priority_reviews.py's select_priority), since at this point in
    a fresh pipeline run no review data exists yet to compute those from."""
    ranked = sorted(rows, key=_score, reverse=True)
    selected = []
    seen_clinics = set()
    for row in ranked:
        clinic = row.get("clinic")
        if len(seen_clinics) >= count and clinic not in seen_clinics:
            continue
        selected.append(row)
        seen_clinics.add(clinic)
    return selected


def run_enrichment_batch(rows: list[dict], priority_count: int,
                          on_progress=None, should_cancel=None, on_phase=None) -> list[dict]:
    if on_phase:
        on_phase("dedupe", {})
    rows = dedupe(rows)

    if on_phase:
        on_phase("website_find", {"total": len(rows)})
    _run_concurrent(rows, _website_find_worker, on_progress, should_cancel)

    if should_cancel and should_cancel():
        return rows

    if on_phase:
        on_phase("site_scan", {"total": len(rows)})
    _run_concurrent(rows, _site_scan_worker, on_progress, should_cancel)

    if should_cancel and should_cancel():
        return rows

    priority_rows = select_priority_leads(rows, priority_count)
    priority_ids = {id(row) for row in priority_rows}
    for row in rows:
        if id(row) not in priority_ids:
            row["notes"] = (row.get("notes") or "") or "not checked - outside review-lookup budget this run"

    if on_phase:
        on_phase("priority_reviews", {"total": len(priority_rows)})
    _run_concurrent(priority_rows, _review_worker, on_progress, should_cancel)

    if on_phase:
        on_phase("done", {})
    return rows


def run_full_pipeline(rows: list[dict], email_field: str, priority_count: int,
                       on_progress=None, should_cancel=None, on_phase=None) -> dict:
    def _verify_phase(phase, extra):
        # run_batch emits its own "done" when verification finishes, not
        # when the whole pipeline is done - remap so the UI doesn't think
        # the job is complete before qualify/enrichment even start.
        if on_phase:
            on_phase("verify_complete" if phase == "done" else phase, extra)

    verify_results = verify_run_batch(rows, email_field, on_progress, should_cancel, _verify_phase)
    for row, result in zip(rows, verify_results):
        if result is not None:
            row.update(result.as_row())
            row["email"] = result.email

    if on_phase:
        on_phase("qualifying", {})
    kept, dropped = qualify(rows)

    enriched = run_enrichment_batch(kept, priority_count, on_progress, should_cancel, on_phase)

    return {"kept": enriched, "dropped": dropped}
