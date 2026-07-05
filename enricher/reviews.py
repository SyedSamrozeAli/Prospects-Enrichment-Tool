import json
import re
import urllib.parse
import urllib.request

from . import config

MISSED_CALL_PATTERNS = [
    # "answer" alone is too generic (matches "no answers, no X-rays" about a
    # diagnosis) - only counts when anchored to a call/phone word nearby.
    r"(?:call(?:ed|ing)?|phone)\b.{0,50}\bno\s*(?:one|body)?\s*(?:ever\s+)?answers?",
    r"no\s*(?:one|body)\s+(?:ever\s+)?answers?\s+(?:the\s+)?phone",
    r"never\s+answer(?:s|ed)?\s+the\s+phone",
    r"couldn'?t\s+get\s+through",
    r"phone\s+(?:just\s+)?(?:goes\s+to\s+|kept\s+going\s+to\s+)?voicemail",
    r"never\s+call(?:s|ed)?\s+back",
    r"hard\s+to\s+(?:book|reach|get\s+an?\s+appointment)",
    r"left\s+(?:\d+\s+)?(?:multiple\s+)?voicemails?",
    r"kept\s+(?:me\s+)?on\s+hold",
    r"no\s+response\s+to\s+(?:my\s+)?calls?",
]


def _find_place(query: str, api_key: str) -> dict | None:
    url = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json?" + urllib.parse.urlencode({
        "input": query,
        "inputtype": "textquery",
        "fields": "place_id",
        "key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    candidates = data.get("candidates") or []
    return candidates[0] if candidates else None


def _place_details(place_id: str, api_key: str) -> dict:
    url = "https://maps.googleapis.com/maps/api/place/details/json?" + urllib.parse.urlencode({
        "place_id": place_id,
        "fields": "opening_hours,reviews",
        "reviews_sort": "newest",  # API defaults to "most_relevant" (trust-building,
        # skews positive); "newest" surfaces the actual last 5 reviews, far more
        # likely to catch an occasional missed-call/booking complaint.
        "key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    return data.get("result") or {}


def _serpapi_find_data_id(query: str, api_key: str) -> str | None:
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode({
        "engine": "google_maps",
        "q": query,
        "type": "search",
        "api_key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    place = data.get("place_results")
    if place and place.get("data_id"):
        return place["data_id"]
    local_results = data.get("local_results") or []
    return local_results[0].get("data_id") if local_results else None


def _serpapi_reviews(data_id: str, api_key: str, sort_by: str = "ratingLow") -> list[dict]:
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode({
        "engine": "google_maps_reviews",
        "data_id": data_id,
        "sort_by": sort_by,
        "api_key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    return data.get("reviews") or []


APIFY_ACTOR = "compass~google-maps-reviews-scraper"


def _apify_reviews(clinic: str, location: str, token: str, max_reviews: int = 8) -> list[dict]:
    query = urllib.parse.quote(f"{clinic} {location}")
    url = f"https://api.apify.com/v2/acts/{APIFY_ACTOR}/run-sync-get-dataset-items?token={token}"
    payload = json.dumps({
        "startUrls": [{"url": f"https://www.google.com/maps/search/{query}"}],
        "maxReviews": max_reviews,
        "reviewsSort": "lowestRanking",  # confirmed via live test - NOT "lowestRating"
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read())


def _extract_missed_call_quotes(texts: list[str]) -> list[str]:
    quotes = []
    for text in texts:
        for pattern in MISSED_CALL_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                quotes.append(text.strip()[:200])
                break
    return quotes


def fetch_review_signals(clinic: str, location: str) -> dict:
    """Pulls opening hours + review signals from whichever keys are configured.
    Google Places (if configured) supplies after_hours_gap and review_themes
    from its top reviews. SerpApi (if configured) is used specifically for
    missed_call_evidence: it can sort by lowest rating first, which surfaces
    genuine complaints far more reliably than Places' fixed top-5 (capped,
    no rating filter, skews positive for well-rated clinics). Returns blanks
    (never raises) for whatever isn't available - those fields fall through
    to the manual research playbook."""
    result = {
        "after_hours_gap": "",
        "missed_call_evidence": "",
        "review_themes": "",
    }

    google_key = config.get("google_places_key")
    if google_key:
        try:
            place = _find_place(f"{clinic} {location}", google_key)
            if place:
                details = _place_details(place["place_id"], google_key)

                hours = details.get("opening_hours", {}).get("weekday_text", [])
                if hours:
                    closes_early_or_weekend = any(
                        "closed" in h.lower() or _closes_before_18(h) for h in hours
                    )
                    result["after_hours_gap"] = "yes" if closes_early_or_weekend else "no"

                review_texts = [r.get("text", "") for r in details.get("reviews", [])]
                quotes = _extract_missed_call_quotes(review_texts)
                if quotes:
                    result["missed_call_evidence"] = " | ".join(quotes[:2])
                if review_texts:
                    result["review_themes"] = " ".join(review_texts[:3])[:300]
        except Exception:
            pass

    serpapi_key = config.get("serpapi_key")
    if serpapi_key and not result["missed_call_evidence"]:
        try:
            data_id = _serpapi_find_data_id(f"{clinic} {location}", serpapi_key)
            if data_id:
                low_rated = _serpapi_reviews(data_id, serpapi_key, sort_by="ratingLow")
                texts = [r.get("snippet") or "" for r in low_rated]
                quotes = _extract_missed_call_quotes(texts)
                if quotes:
                    result["missed_call_evidence"] = " | ".join(quotes[:2])
        except Exception:
            pass

    # Last resort: Apify can pull a much deeper review history (not capped at
    # ~5-8 like Places/SerpApi), but costs real per-run compute - only spent
    # when the cheaper tiers above genuinely found nothing.
    apify_token = config.get("apify_token")
    if apify_token and not result["missed_call_evidence"]:
        try:
            items = _apify_reviews(clinic, location, apify_token)
            texts = [item.get("text") or "" for item in items]
            quotes = _extract_missed_call_quotes(texts)
            if quotes:
                result["missed_call_evidence"] = " | ".join(quotes[:2])
        except Exception:
            pass

    return result


def _closes_before_18(weekday_line: str) -> bool:
    match = re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)\s*$", weekday_line.strip(), re.IGNORECASE)
    if not match:
        return False
    hour, _, meridiem = match.groups()
    hour = int(hour)
    if meridiem.upper() == "PM" and hour != 12:
        hour += 12
    return hour < 18
