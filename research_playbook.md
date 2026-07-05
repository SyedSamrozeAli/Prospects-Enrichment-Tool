# Manual Research Playbook

Run this **after** `enrich_leads.py` has produced `Gold Leads Research.xlsx`. The tool
auto-fills what's scrapeable (booking method, signature service, languages, existing
automation). This playbook fills the judgment fields it can't get reliably —
**decision_maker_role, recent_news_hook, brand_voice, missed_call_evidence,
after_hours_gap, review_themes** — and lets you override the auto-computed
`primary_wedge` when your own read of the clinic disagrees with the heuristic.

Budget **~5 minutes per lead**. Do this only for `research_status = needs_manual` rows —
that will be most of them unless a Google Places API key is configured.

---

## Step 1 — Decision-maker role (30 sec)
Search `{name} {clinic} LinkedIn`, or check the website's About/Team page.
- **Owner/founder/DDS/DVM/MD** → pitch angle = revenue lost per missed call, their time back
- **Office/practice manager** → pitch angle = staff workload, stress of phone tag
- **Marketing/other** → treat as a warm intro path, not the final decision-maker; soften the CTA

**Fill in:** `decision_maker_role` — one of `owner`, `office_manager`, `marketing`, `unknown`

## Step 2 — Recent-news hook (60 sec)
Check, in order: Google Business Profile "Updates" tab → Instagram → website news/blog.
Look for: new location, award, anniversary, new hire, expanded hours, a seasonal promo.

**Good hook:** "Congrats on the new Round Rock location — expanding usually means the
front desk phone gets busier before staffing catches up."
**Weak hook (don't use):** "I saw you're a dental clinic in Austin." (not specific, could
apply to any lead in the list — if it's interchangeable across leads, it's not a hook)

**Fill in:** `recent_news_hook` — one sentence, or leave blank if nothing genuine turned up
(don't force it — Step 3's review quote is a strong enough fallback opener)

## Step 3 — Read the 5 most recent Google reviews (2 min)
Open the clinic on Google Maps → Reviews → sort by "Newest."
- Scan for missed-call/booking-friction language: *"couldn't get through," "no one
  answered," "left three voicemails," "hard to book an appointment," "on hold forever."*
  If found, copy the exact quote — this becomes your strongest email opener.
- Note one genuine compliment theme (fast service, friendly staff, gentle with kids/pets,
  painless procedure) — use it to open warm before pivoting to the pain.

**Fill in:**
- `missed_call_evidence` — exact quote (with reviewer's first name if shown), or blank
- `review_themes` — 3-5 words on what patients consistently praise

## Step 4 — Confirm after-hours gap (30 sec)
Check Google Business Profile hours. If the clinic closes by 5-6pm on weekdays and/or is
closed weekends, that's a real gap — patients still search and try to book outside those
hours.

**Fill in:** `after_hours_gap` — `yes` / `no`

## Step 5 — Brand voice (30 sec)
Skim the homepage/About copy for 20 seconds.
- **Formal/clinical** (hospital-style language, credentials-forward) → mirror that register,
  no slang, no exclamation points
- **Casual/aesthetic** (first-name friendly, emoji, lifestyle photography) → warmer,
  more conversational email tone

**Fill in:** `brand_voice` — `formal` or `casual`

## Step 6 — Override the wedge if needed (30 sec)
The tool picks `primary_wedge` by priority: missed-call evidence > phone-only booking >
after-hours gap > no-show/reschedule (default fallback). If your Step 3 read surfaces a
stronger, more specific angle than what's in the sheet, overwrite `primary_wedge` and
`personalization_hook` directly — you now have better information than the heuristic did.

## Optional — Competitor glance (60 sec, only for your top 10-15 leads)
Search `{clinic type} near {city}` on Google Maps. If a nearby competitor's site shows
online booking / 24-7 chat and this lead doesn't, that's a legitimate FOMO line: *"other
clinics near you already let patients book at midnight — right now that patient just
calls the next one on the list."*

---

## Quality bar before moving to email templates
For each lead, you should be able to answer: **"What is the one sentence in this email
that could only be true of this specific clinic?"** If the answer is nothing — the hook is
too generic — go back to Step 2 or Step 3 rather than sending a templated email with a
name swapped in.
