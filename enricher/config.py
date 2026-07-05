import json
import os
from functools import lru_cache

_CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "research_config.json")

_DEFAULTS = {
    # Optional API keys for the review/hours miner (enricher/reviews.py).
    # Without these, missed_call_evidence / after_hours_gap / review_themes
    # are left blank and flagged for the manual playbook instead.
    "serpapi_key": None,
    "google_places_key": None,
    # Fallback only - used when serpapi_key is set but still finds no
    # missed-call evidence in its ~8 low-rated reviews. Pulls a much deeper
    # review history via the compass/google-maps-reviews-scraper actor, at
    # real per-run Apify compute cost, so it's spent only when needed.
    "apify_token": None,

    "max_workers": 4,
    "page_timeout_s": 15,
}


@lru_cache(maxsize=1)
def _load() -> dict:
    cfg = dict(_DEFAULTS)
    if os.path.exists(_CONFIG_PATH):
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def get(key: str):
    return _load()[key]
