# Cold Email Templates — AI Voice Agent Receptionist

Pick the template by each lead's `primary_wedge` column in `Gold Leads Research.xlsx`
(after the manual playbook pass may have overridden it). **Rule: the first sentence must
use `personalization_hook` or the Step-3 review quote — never open with a generic line
that could be sent to any clinic on the list.**

## Merge fields
`{{first_name}}` `{{clinic}}` `{{signature_service}}` `{{personalization_hook}}`
`{{missed_call_quote}}` `{{languages}}` `{{reviewer_name}}` (from the quoted review, if shown)

## Which template to use
| `primary_wedge` value | Template |
|---|---|
| `missed_calls` | A |
| `phone_only_booking` | B |
| `after_hours` | C |
| `no_show_reschedule` | D |

---

## Template A — Missed calls (strongest wedge; use a real review quote)

**Subject options:**
- "saw this review about {{clinic}}"
- "{{first_name}} — quick one about your front desk"

**Body:**
> Hi {{first_name}},
>
> I came across a review on {{clinic}}'s page: *"{{missed_call_quote}}"* — and noticed it's
> not the only one mentioning trouble getting through by phone.
>
> We build AI voice receptionists for clinics like yours — it answers every call in
> seconds, handles FAQs, and books/reschedules/cancels appointments directly into your
> calendar, 24/7. No more missed calls turning into a competitor's booking.
>
> Worth a 10-minute look? Happy to show you exactly how it'd sound answering for
> {{clinic}}.
>
> [Name]

---

## Template B — Phone-only booking (no online booking widget detected)

**Subject options:**
- "does {{clinic}} take bookings after hours?"
- "{{first_name}} — the {{signature_service}} booking question"

**Body:**
> Hi {{first_name}},
>
> Checked out {{clinic}}'s site — looks like booking {{personalization_hook}} still means
> calling in. That works fine during business hours, but every call that comes in while
> the line's busy or after you close is a patient who might just call the next clinic.
>
> We build AI voice agents that answer instantly, handle common questions, and book
> straight into your schedule — so the phone stops being the bottleneck.
>
> Open to a quick look at how it'd handle a real call for {{clinic}}?
>
> [Name]

---

## Template C — After-hours gap

**Subject options:**
- "who answers {{clinic}}'s phone at 8pm?"
- "{{first_name}} — after-hours calls at {{clinic}}"

**Body:**
> Hi {{first_name}},
>
> Noticed {{clinic}} closes up in the evening / on weekends — but patients don't stop
> searching and calling then. Right now those calls likely go to voicemail (or nowhere).
>
> Our AI voice receptionist covers the phone 24/7 — answering FAQs and booking, canceling,
> or rescheduling appointments any time a patient calls, even when your team's off the
> clock.
>
> Want to hear a quick sample of it handling an after-hours call for {{clinic}}?
>
> [Name]

---

## Template D — No-show / reschedule (default fallback wedge)

**Subject options:**
- "cutting no-shows at {{clinic}}"
- "{{first_name}} — quick question about reschedules"

**Body:**
> Hi {{first_name}},
>
> Clinics offering {{personalization_hook}} tend to lose real revenue to no-shows and
> last-minute cancellations that never get rebooked — usually because reaching the office
> to reschedule is more friction than patients bother with.
>
> We build AI voice agents that call for confirmations, and let patients reschedule or
> cancel by just calling in and talking — filling that slot automatically instead of
> leaving it empty.
>
> Worth 10 minutes to see how it'd work for {{clinic}}?
>
> [Name]

---

## Sanity check before sending
Read the merged email once as if you were {{first_name}}. If nothing in the first two
sentences proves you looked at *their* clinic specifically — stop and go back to the
[research playbook](research_playbook.md) rather than sending it.
