import json
import urllib.parse
import urllib.request

from . import config
from .reviews import _find_place


def _find_website_via_serpapi(clinic: str, location: str, api_key: str) -> str:
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode({
        "engine": "google_maps",
        "q": f"{clinic} {location}",
        "type": "search",
        "api_key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    place = data.get("place_results")
    if not place:
        local_results = data.get("local_results") or []
        place = local_results[0] if local_results else {}
    return place.get("website") or ""


def _find_website_via_places(clinic: str, location: str, api_key: str) -> str:
    place = _find_place(f"{clinic} {location}", api_key)
    if not place:
        return ""
    url = "https://maps.googleapis.com/maps/api/place/details/json?" + urllib.parse.urlencode({
        "place_id": place["place_id"],
        "fields": "website",
        "key": api_key,
    })
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read())
    return (data.get("result") or {}).get("website") or ""


def find_website(clinic: str, location: str) -> str:
    """Looks up a clinic's official website via whichever API keys are
    configured - both Google Places and SerpApi's Google Maps engine return
    the business's listed website for free alongside data we already fetch
    elsewhere. Tries SerpApi first (cheaper, one call); falls back to Places.
    Returns "" (never raises) if neither key is configured or nothing is found."""
    serpapi_key = config.get("serpapi_key")
    if serpapi_key:
        try:
            website = _find_website_via_serpapi(clinic, location, serpapi_key)
            if website:
                return website
        except Exception:
            pass

    google_key = config.get("google_places_key")
    if google_key:
        try:
            return _find_website_via_places(clinic, location, google_key)
        except Exception:
            pass

    return ""
