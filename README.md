# Prospects Enrichment Pipeline

## What this project is

A local pipeline that turns a raw, scraped list of clinic/healthcare leads (name, email, clinic, maybe a website/rating) into a **verified, deduplicated, and personalization-ready** list for cold email outreach — built specifically for selling an **AI voice agent receptionist** into clinics (dental, aesthetic, veterinary, chiropractic, physical therapy, dermatology, ophthalmology, etc.).

The pipeline exists because raw scraped lead lists have two separate, unrelated problems that both need solving before a cold email is worth sending:

1. **Which emails are actually real?** A naive SMTP check isn't enough — Microsoft 365/Outlook and Spamhaus routinely block the *verification probe itself*, producing false "unknown" results on perfectly good addresses. The verifier here distinguishes a genuinely dead mailbox from a merely-blocked check, so good leads don't get thrown away by mistake.
2. **What do you actually say to each clinic?** A generic "hi, we sell AI receptionists" email doesn't convert. The enrichment engine scans each clinic's own website and Google reviews to find real, provable evidence of the *specific* pain a voice agent solves for that clinic — no online booking, calls going unanswered, being closed nights/weekends — so every email opens with something true and specific, not a template with a name swapped in.

Everything runs locally through one browser UI (three tabs: **Verify**, **Enrich**, **Full Pipeline**), backed by a small Flask app and a set of standalone Python modules/CLI scripts that do the same work programmatically. Your lead data never leaves your machine except for the specific optional API calls you configure (Google Places / SerpApi / Apify) — the tool works with zero API keys, it just falls back to flagging fields for manual research instead of auto-filling them.

---

## What the app provides

**Email verification**
- Live SMTP mailbox verification (not just MX/syntax checks) — connects and probes without ever sending real mail
- Distinguishes a genuinely dead address from a merely-blocked verification probe (e.g. Outlook 365/Spamhaus blocking the check itself)
- Detects disposable domains, free-mail providers, role addresses (`info@`, `sales@`), and catch-all domains
- Typo suggestions for likely misspelled domains (`did_you_mean`)
- SPF/DMARC presence check and Gravatar existence check, folded into a 0–100 confidence score
- Automatic greylist/rate-limit retry pass, so a temporary rejection doesn't get mislabeled as invalid
- Per-domain throttling so verification never hammers one mail server into rate-limiting you

**Lead enrichment**
- Automatic website discovery for leads with a blank `website` column (via Google Places/SerpApi)
- Detects booking method: online-booking widget (30+ known vendors) vs. phone-only vs. unclear
- Identifies the clinic's signature service from its own site copy (Botox, Invisalign, TPLO, etc. — category-aware by clinic type)
- Detects languages served, existing chat/automation widgets already in use, and rough site tech maturity
- Estimates call volume (and therefore missed-call exposure) from the clinic's own rating × review count
- Pulls real missed-call complaints and after-hours gaps from Google reviews/hours — sorted to surface complaints, not just "most relevant" positive reviews
- Computes a `primary_wedge` (which pain to lead the email with) and a `personalization_hook` per lead, automatically

**Pipeline orchestration**
- One-file-in, one-file-out full pipeline: verify → auto-drop dead emails → dedupe → enrich
- Policy-aware qualification: dead emails dropped, catch-all/blocked ones kept but flagged for manual re-check, never silently discarded
- Duplicate-row collapsing by email first, then by clinic name — merges partial data instead of picking one row arbitrarily
- Cost-controlled enrichment: paid review lookups run only on a priority-ranked subset (size you choose), with a three-tier fallback chain (Places → SerpApi → Apify) so budget is only spent going deeper when the cheaper tiers come up empty
- Full audit trail — every dropped lead is downloadable separately with the exact reason it was excluded

**Interface**
- Single-page browser UI, no build step — drag-and-drop file upload per tab
- Live progress bar, phase labels, and a scrolling log while a job runs
- Jobs persist across page refreshes and can be canceled mid-run
- Filtered downloads (by verification status, or the full enriched/dropped sets)
- Works fully offline/keyless — without any API keys configured, enrichment still runs the free website-scan signals and simply flags the rest for the manual research playbook

**Supporting workflow docs**
- `research_playbook.md` — a checklist for the manual research the APIs can't do (decision-maker, recent news, brand voice, low-star review reading)
- `email_templates.md` — four cold-email templates keyed to each lead's `primary_wedge`
- `Research Columns Reference.xlsx` — a full explainer of every enrichment column and exactly how it's calculated

---

## The three tabs, at a glance

1. **Verify** — validates each email live (MX, SMTP, syntax) so you're not sending to dead addresses.
2. **Enrich** — for each clinic, scans its website (booking method, signature service, languages, existing chat tools) and pulls Google review / opening-hours signals (missed-call complaints, after-hours gaps) to find the strongest cold-email angle per lead.
3. **Full Pipeline** — runs Verify → drops dead emails → runs Enrich, in one pass, from one raw upload.

---

## What each tab does

### Verify
Drop in a CSV with an email column. Validates every address live over SMTP (with MX/syntax/disposable/catch-all checks first), shows a real-time progress bar and log, and lets you download the results filtered by `all` / `valid` / `risky` / `unknown` / `invalid` / `non-role`.

### Enrich
Drop in a CSV or XLSX of leads (needs at minimum a `clinic` name; `website`, `Type`, `location`, `rating`, `review count` all improve the output if present — blanks are handled gracefully). Runs, in order:
1. **Dedupe** — collapses duplicate rows (same email, or same clinic under two contacts), merging whichever row has the more complete data rather than picking one arbitrarily.
2. **Website backfill** — if `website` is blank, looks it up via Google Places/SerpApi (data they already return for free, since we're not calling anything new for this).
3. **Site scan** — every lead, no API cost: detects online-booking vendors vs. phone-only booking, the clinic's signature service, languages served, existing chat/automation widgets, and a rough call-volume estimate from its own rating/review count.
4. **Priority review lookup** — a paid step (Places/SerpApi/Apify), so it's only run on the top N leads by (rating × review count) — N is a field in the UI, default 20. This is what finds missed-call complaints and after-hours gaps; everyone else gets a clear note that they weren't checked ("outside review-lookup budget this run") rather than a false blank.

Output: one enriched sheet with a `primary_wedge` (which pain to lead the email with) and `personalization_hook` per lead, ready for the manual research playbook and email templates (see below).

### Full Pipeline
Verify → auto-qualify → Enrich, from one raw file. Qualification is the key policy decision baked in here: **genuinely dead emails get dropped** (no mail server, confirmed non-existent, disposable domain), but **catch-all and "blocked" results are kept and enriched anyway**, tagged for manual re-check — because a blocked SMTP probe usually just means the target's mail provider (commonly Outlook 365) is blocking the *verification probe itself*, not that the mailbox is bad. Downloads: the enriched leads, plus a separate "dropped" file listing exactly what got excluded and why, so nothing silently vanishes.

---

## Setup

### 1. Install dependencies
```bash
cd "Email Verifier"
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install flask flask-cors dnspython email-validator openpyxl playwright
playwright install chromium
```

### 2. (Optional) Configure API keys for deeper enrichment
Copy `research_config.example.json` to `research_config.json` and fill in whichever keys you have — every field is optional. Without any of them, `missed_call_evidence`, `after_hours_gap`, and `review_themes` are left blank and flagged for manual research instead (see `research_playbook.md`).

```json
{
  "google_places_key": null,
  "serpapi_key": null,
  "apify_token": null,
  "max_workers": 4,
  "page_timeout_s": 15
}
```

The three review-lookup keys form a **cost-ordered fallback chain**, each one only called if the previous one found nothing:

| Tier | Provides | Cost | Why it's here |
|---|---|---|---|
| `google_places_key` | opening hours, ~5 recent reviews | Google Cloud free credit ($200/mo) | Cheapest, checked first |
| `serpapi_key` | reviews sorted by lowest rating first (~8) | 250 free searches/month | Targets complaints directly instead of hoping they're in the "top 5" |
| `apify_token` | much deeper review history (dozens+), via the `compass/google-maps-reviews-scraper` actor | real per-run compute cost | Last resort — only spent when the free/cheap tiers genuinely come up empty |

Getting a Google Places key requires a Google Cloud billing account (card on file, but the $200/month credit covers this volume easily). SerpApi and Apify both offer developer accounts with a free tier. Check each provider's current pricing page before relying on this table long-term — terms change.


### 3. Run the app
Two terminals, from the project folder:

**Terminal 1 — backend:**
```bash
python verify-app.py
```
You'll see either:
```
[SMTP OK] Port 25 is reachable - live mailbox verification is active.
```
or
```
[SMTP BLOCKED] Port 25 is blocked on this network - running in offline mode.
  Results will use 'unknown' + a confidence score instead of a false 'valid'.
```

**Terminal 2 — frontend:**
```bash
python -m http.server 3000
```

Then open **http://localhost:3000/index.html** — pick a tab, drop a file, download the result when done. Jobs persist across page refreshes.

---

## After enriching: the research + outreach workflow

The enriched sheet flags which leads still need a human pass (`research_status = needs_manual` — anything missing `decision_maker_role`, `recent_news_hook`, `brand_voice`, or where the paid review lookup didn't run/find anything):

1. **`research_playbook.md`** — a ~5-minute-per-lead checklist for filling in what the tool can't get automatically (who the decision-maker is, a recent news hook, brand voice, and a manual pass on Google reviews filtered to 1-3 stars, which the APIs can't do).
2. **`email_templates.md`** — four cold-email templates (missed calls / phone-only booking / after-hours / no-show-reschedule), picked per lead by its `primary_wedge` column.
3. **`Research Columns Reference.xlsx`** — a full explainer of every enrichment column: what it's for, exactly how it's calculated, and whether it's automatic or needs the manual playbook.

---

## Project structure

Everything the running app actually needs lives in these files — this is what gets pushed:

```
verify-app.py          Flask backend - serves /verify, /enrich, /pipeline + shared job endpoints
index.html              single-page frontend - tab bar (Verify / Enrich / Full Pipeline)
leads_io.py             format-agnostic (csv/xlsx) lead I/O, from a path or raw upload bytes

verifier/               email verification engine (MX, SMTP, syntax, catch-all, SPF/DMARC, throttling)
enricher/
  pipeline_driver.py     orchestrates verify -> qualify -> dedupe -> website find -> site scan
                         -> priority-gated review lookup, behind one shared progress/phase contract
  dedupe.py               duplicate-row collapsing (by email, then by clinic name)
  qualify.py              verification-result tiering (what to drop vs. keep-but-flag)
  enrich.py               per-lead site scan + review-lookup combination
  site_scan.py, reviews.py, website_finder.py, wedge.py, signatures.py, sheet.py, config.py
                         the individual scan/lookup/scoring building blocks

research_playbook.md   manual research checklist
email_templates.md     cold-email templates keyed by wedge
```

`temp/` holds standalone CLI scripts for local, one-off, or scripted use (`dedupe_leads.py`, `enrich_leads.py`, `find_missing_websites.py`, `refresh_priority_reviews.py`) — they call the exact same `enricher/` functions the app uses, just from the command line instead of the browser. That folder is git-ignored on purpose: it's a convenience layer for working on a file locally, not something the deployed app depends on, so it never gets pushed.

---

## Configuration reference

### `verifier_config.json` (copy from `verifier_config.example.json`)
Controls the email verification engine.

- `helo_hostname` — the domain the verifier identifies itself as on SMTP (HELO/EHLO + MAIL FROM). Defaults to this machine's hostname. The verifier never sends an actual email (it disconnects right after the RCPT check, before the DATA stage), so setting this to a domain you own is safe for that domain's sending reputation — only the probing IP address accumulates any reputation signal, not the domain.
- `max_workers` (15) — concurrent verification threads.
- `per_domain_max_concurrent` (2) / `per_domain_delay_s` (1.0) — throttles how hard any single mail server gets hit, to avoid rate-limit blocks.
- `catchall_probe_count` (2) — random addresses probed per domain to detect catch-all (accept-everything) domains.
- `enable_second_pass` (true) / `greylist_retry_delay_s` (90) — greylisted/rate-limited addresses are automatically re-checked after this delay, recovering mailboxes a single pass would miss.
- `enable_gravatar` (true) — best-effort free Gravatar existence check, used only to refine confidence on ambiguous (catch-all/unknown) results.

### `research_config.json` (copy from `research_config.example.json`)
Controls the enrichment engine — see the API key table above. Also:
- `max_workers` (4) — concurrent enrichment threads (Playwright site scans + review lookups).
- `page_timeout_s` (15) — per-site timeout for the headless browser scan. Some sites block headless browsers outright (bot detection); these show up as `notes: site_unreachable` rather than failing the whole batch.

---

## Output columns

### From Verify
`status` (valid/invalid/risky/unknown), `reason`, `confidence` (0-100), `is_role`, `is_disposable`, `is_free`, `is_catch_all`, `did_you_mean` (typo suggestion), `mx_host`, `provider`, `smtp_message`, `has_spf`, `has_dmarc`, `has_gravatar`, `reliable`.

`unknown` means the mailbox could not be confirmed either way (SMTP unreachable, blocked, or still ambiguous after retry) — treat it as "needs review," not as invalid. `risky` means the domain accepts all mail (catch-all) or is a provider known to accept-then-bounce (e.g. Yahoo/AOL), so a 250 response there isn't trustworthy on its own.

### From Enrich (see `Research Columns Reference.xlsx` for full detail)
`booking_method`, `booking_vendor`, `signature_service`, `languages`, `existing_automation`, `site_tech_maturity`, `phone_number`, `independent_vs_chain`, `call_volume_proxy`, `appointment_dependency`, `missed_call_evidence`, `after_hours_gap`, `review_themes`, `decision_maker_role`, `recent_news_hook`, `brand_voice`, `primary_wedge`, `personalization_hook`, `research_status`, `notes`.

### From Full Pipeline
Everything from both, plus `verification_tier` (`confirmed` / `catch_all_review` / `unverified_recover`) on kept rows.
