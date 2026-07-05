import re
import threading

from playwright.sync_api import sync_playwright

from . import config
from .signatures import BOOKING_VENDORS, AUTOMATION_WIDGETS, SERVICE_KEYWORDS, classify_type

PHONE_RE = re.compile(r"tel:([+\d][\d\s\-().]{6,20})")
LOCATIONS_NAV_RE = re.compile(r"\blocations\b", re.IGNORECASE)

_thread_local = threading.local()


def _get_browser():
    """One Playwright + Chromium instance per worker thread, reused across leads."""
    browser = getattr(_thread_local, "browser", None)
    if browser is None:
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True)
        _thread_local.pw = pw
        _thread_local.browser = browser
    return browser


def _first_matching_service(text_lower: str, category: str) -> str:
    for keyword in SERVICE_KEYWORDS.get(category, []) + SERVICE_KEYWORDS["general"]:
        if keyword in text_lower:
            return keyword.title()
    return ""


def _detect_vendors(html_lower: str, table: dict) -> list[str]:
    return [name for name, sigs in table.items() if any(sig in html_lower for sig in sigs)]


def scan_site(website: str, clinic_type: str, timeout_s: int | None = None) -> dict:
    """Renders `website` and extracts booking/automation/service/language/phone signals.
    Never raises - on any failure returns a result dict with site_reachable=False and a note."""
    result = {
        "site_reachable": False,
        "booking_method": "",
        "booking_vendor": "",
        "signature_service": "",
        "languages": "",
        "existing_automation": "",
        "site_tech_maturity": "",
        "phone_number": "",
        "independent_vs_chain": "",
        "notes": "",
    }

    if not website:
        result["notes"] = "no_website"
        return result

    timeout_ms = (timeout_s or config.get("page_timeout_s")) * 1000

    try:
        browser = _get_browser()
        context = browser.new_context(user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ))
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        page.goto(website, wait_until="domcontentloaded", timeout=timeout_ms)
        html = page.content()
        text = page.inner_text("body")
        lang_attr = page.get_attribute("html", "lang") or ""
        context.close()
    except Exception as exc:
        result["notes"] = f"site_unreachable: {exc.__class__.__name__}"
        return result

    html_lower = html.lower()
    text_lower = text.lower()
    category = classify_type(clinic_type)

    result["site_reachable"] = True

    booking_vendors = _detect_vendors(html_lower, BOOKING_VENDORS)
    if booking_vendors:
        result["booking_method"] = "online_booking"
        result["booking_vendor"] = ", ".join(booking_vendors)
    elif "tel:" in html_lower or re.search(r"\bcall\s+(us|now|to\s+(book|schedule))\b", text_lower):
        result["booking_method"] = "phone_only"
    else:
        result["booking_method"] = "unclear"

    result["signature_service"] = _first_matching_service(text_lower, category)

    automation = _detect_vendors(html_lower, AUTOMATION_WIDGETS)
    result["existing_automation"] = ", ".join(automation) if automation else "none_detected"

    langs = set()
    if lang_attr:
        langs.add(lang_attr.split("-")[0].lower())
    for hreflang in re.findall(r'hreflang=["\']([a-zA-Z\-]+)["\']', html):
        code = hreflang.split("-")[0].lower()
        if code != "x" and len(code) == 2:  # skip x-default and other non-ISO markers
            langs.add(code)
    for marker in ["العربية", "عربي", "español", "français"]:
        if marker in text:
            langs.add({"العربية": "ar", "عربي": "ar", "español": "es", "français": "fr"}[marker])
    result["languages"] = ", ".join(sorted(langs)) if langs else "en (assumed)"

    phone_match = PHONE_RE.search(html)
    if phone_match:
        result["phone_number"] = phone_match.group(1).strip()

    maturity_signals = 0
    if "viewport" in html_lower:
        maturity_signals += 1
    if website.startswith("https://"):
        maturity_signals += 1
    if any(fw in html_lower for fw in ["wix.com", "squarespace", "webflow", "wordpress", "shopify"]):
        maturity_signals += 1
    result["site_tech_maturity"] = "modern" if maturity_signals >= 2 else "dated"

    result["independent_vs_chain"] = "chain" if LOCATIONS_NAV_RE.search(text) else "independent"

    return result
