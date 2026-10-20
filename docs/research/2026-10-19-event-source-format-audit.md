# Event source format audit — CA HPDE/track-day first-party pages

Date: 2026-10-19. Scope: what labeled, machine-usable data real event-detail
pages expose — especially where the actual **driver entry fee** lives vs
passenger/coaching/discount/ancillary amounts — and whether deterministic
parsing or LLM extraction is the right tool per source. Raw excerpts backing
every claim are in `tests/fixtures/research/` (see its README); full captures
are in `tests/fixtures/live/` and `~/.cache/ca-hpde-tracker/cache.sqlite3`
(2026-10-19 refresh). Live fetches on 2026-10-19 honored robots.txt (TNiA
crawl-delay 10s; nasasocal.com crawl-delay 30s) with ≥2s pacing per host and no
auth, captcha, or paywall circumvention.

## Sample count and diversity matrix

28 event-detail pages inspected (27 readable + 1 access-denied), across 11
organizers and 8 distinct serving platforms:

| Organizer | Platform / stack | Detail pages | Fee visible pre-registration? | How obtained |
| --- | --- | --- | --- | --- |
| Speed Ventures | speedventures.com, ASP.NET WebForms | 7 (ids 1034, 1035, 1038, 1039, 1041, 1044, 1047) | Yes — labeled `Price:` | cache |
| Speed District | speeddistrict.com, WordPress + Event Espresso | 3 | Yes — ticket table + JSON-LD offers | cache |
| SoCal Drivers Club | socaldriversclub.com, Squarespace Commerce | 2 (more in cache) | Yes — Product JSON-LD + variants JSON | cache |
| Hooked On Driving | hookedondriving.motorsportreg.com (MSR subdomain) | 3 | Partial — "starting at $X per day" prose | cache |
| SpeedSF | speedsf.motorsportreg.com (MSR subdomain) | 2 | Mixed — prose on one, absent on other | cache |
| PCA Calif. Central Coast | www.motorsportreg.com | 1 | Yes — prose rate table (messy) | cache |
| Turn8 Trackdays | www.motorsportreg.com | 1 | No — only passenger fee in prose | cache |
| LightSpeed | www.motorsportreg.com | 1 | Partial — "earlybird starting $425" prose | cache |
| SCCA Track Night | www.motorsportreg.com + tracknightinamerica.com | 2 | Yes — on TNiA site only | cache + live |
| OnGrid | ongridtrack.com, Squarespace events | 1 (+calendar, home) | Yes — tiered HTML pricing table | live |
| NASA SoCal | members.drivenasa.com + nasasocal.com | 2 | No — entry prices behind account | live |
| (platform) ClubRegistration | clubregistration.net, ColdFusion | 1 attempted | n/a — anonymous access denied | cache |

Venue diversity: Buttonwillow (Classic 13CW, Circuit), Streets of Willow, Big
Willow, Chuckwalla, Thunderhill (East 3mi, West 2mi, 5mi), Laguna Seca, Sonoma.
Format diversity: single day, two-day, half-day, Thursday/Friday weekday,
evening (TNiA), open-track no-sessions (SDC), tiered time-based pricing
(OnGrid), member/non-member (PCA, TNiA, SDC).

## Per-source findings

### 1. Speed Ventures — speedventures.com (ASP.NET)

Pages: `https://www.speedventures.com/events/Detail.aspx?id=1038` (Streets of
Willow, Sat 2026-10-31) and six siblings (1034, 1035, 1039, 1041, 1044, 1047).
Observed 2026-10-19 (cache).

- **Labeled fields, consistent across all 7 pages**: `Date:`/`Dates:`,
  `Price:`, `Instruction:`, `Track:`, `Configuration:`, `Timing:` rendered as
  `<span class="font-weight-bold">Label:</span> value` pairs. Example (id=1038):
  `"Price:" → "$340"`, `"Date:" → "Saturday, October 31, 2026"`,
  `"Configuration:" → "Full Course with Bowl and Blowpass CW on Saturday"`.
- Two-day events switch the label to plural `Dates:` with a range:
  `"Saturday, October 24, 2026 - Sunday, October 25, 2026"` (id=1034) — a
  one-character trap for a naive `Date:` matcher.
- The `Price:` value is the driver entry fee; per-day basis for multi-day
  events is implied (each day registered separately), not stated on the page —
  record basis as per-day only with a conditions note, or `unknown`.
- Free-text body contains distractor amounts: `"$20 administration fee"` for
  unreturned transponders (id=1038), `"$25 camping add-on"` (id=1034). First
  dollar on the page IS the entry fee here, but only because the labeled
  `Price:` block precedes the prose — anchor on the label, never document
  order.
- No JSON-LD, no microdata. Registration is on-site (same host).
- Extraction: **deterministic** — match the bold-label spans; fixture
  `speedventures-detail-1038.excerpt.html`, `speedventures-detail-1034.excerpt.html`.

### 2. Speed District — speeddistrict.com (WordPress + Event Espresso)

Pages: `https://speeddistrict.com/eventz/buttonwillow-raceway-13cw-october-31-november-1-2026/`,
`.../big-willow-willow-springs-november-14-2026/`,
`.../big-willow-willow-springs-october-24-2026/`. Observed 2026-10-19 (cache).

- **schema.org Event JSON-LD** (Yoast + Event Espresso): `name`, `startDate`/
  `endDate` with timezone (`"2026-10-31T08:00:00-07:00"`), `location.address`,
  `offers[]` with `price`/`priceCurrency`/`validFrom`/`validThrough`/
  `availability`.
- **Critical gap**: JSON-LD offers are unlabeled. For the Buttonwillow
  two-day event the offers are just amounts; the meaning lives in the
  Event Espresso ticket-selector table
  (`tr.tckt-slctr-tbl-tr` → `td.tckt-slctr-tbl-td-name strong`):
  `"Both Days - Sat + Sun, 8am to 5pm (Full Throttle Entry) | $850.00"`,
  `"Saturday - Full Day ... | $425.00"`, `"Saturday - Half Day, 1pm to 5pm
  (Afternoon Apex) | $300.00"`. Taking `min(offers)` from JSON-LD would report
  $300 (a half-day product) as the entry fee — wrong by $125.
- Extraction: **deterministic** — JSON-LD for identity/dates/venue, ticket
  table for labeled packages; map "Full Day"→basis=day, "Both Days"→weekend,
  "Half Day"→day with conditions. Fixtures
  `speeddistrict-bw-2day.event.jsonld.json`, `speeddistrict-bw-2day.tickets.txt`.

### 3. SoCal Drivers Club — socaldriversclub.com (Squarespace Commerce)

Pages: `https://www.socaldriversclub.com/event-registration/p/chuckwalla-valley-raceway-cw-dec-4-2026`,
`.../p/buttonwillow-classic-cw13-111226-pre-gta`. Observed 2026-10-19 (cache).

- Events are sold as **Squarespace products**. Two machine-readable fee
  sources per page: Product JSON-LD (`"offers": {"price": 400.0,
  "priceCurrency": "USD", "availability": "InStock", "sku": "SDCDEC426CW"}`)
  and the embedded commerce `"variants"` JSON, which is richer:
  `{"price": {"decimalValue": "475.00"}, "salePrice": {"decimalValue":
  "400.00"}, "onSale": true, "stock": {"quantity": 39}}`.
- JSON-LD price is the **current effective price** (sale if on sale); variants
  give list vs sale and live inventory. Visible text confirms: `"Sale Price:
  $400.00 Original Price: $475.00 Only 39 left in stock"`.
- Date, venue, and layout are only in the product **title**
  (`"Chuckwalla CW 12/4/26 [Friday]"`) and description prose — no Event
  JSON-LD. Needs a title parser (`MM/DD/YY`, direction token, `[Weekday]`).
- Description is structured enough to regex experience level ("High
  Intermediate and Advanced"), format ("40 CAR LIMIT | ~8 HOURS OF OPEN TRACK |
  NO SESSIONS | NO RUN GROUPS"), and coaching as a separate off-page product
  (`socaldriversclub.com/coaching` — never a driver-entry amount).
- The same events are cross-listed on MSR
  (`motorsportreg.com/events/sdc-buttonwillow-cw13-nov-12th-...-935030`)
  **without any fee** — the SDC site is the fee authority; MSR copy says
  "Become a member on OUR WEBSITE or continue here", and membership pricing
  differs from the public product price.
- Extraction: **deterministic** for price/stock/sku; title parse for
  date/venue; LLM useful only for prose niceties. Fixtures
  `sdc-chuckwalla-dec4.product.json`, `sdc-buttonwillow-pregta.product.json`,
  `msr-sdc-buttonwillow-1112.about.txt`.

### 4. MotorsportReg event pages — www.motorsportreg.com and org subdomains (Nuxt SSR)

Pages sampled: PCA CCCR (`/events/cccr-buttonwillow-circuit-10-24-2026-...-088183`),
Turn8 (`/events/10-24-25-sonoma-raceway-103db-turn8-trackdays-543372`),
LightSpeed (`/events/11-7-8-laguna-seca-92db-...-070812`), SDC (`...-935030`),
SCCA TNiA (`...-124224`), Speed Ventures cross-listing (`...-527980`), plus HOD
and SpeedSF on their branded subdomains. Observed 2026-10-19 (cache).

- **Deterministic layer**: one Event JSON-LD per page with `name`,
  `startDate`/`endDate` (date-only), `location.name` + `geo`,
  `organizer.name`/`url`, `eventStatus`, and an `offers` object that has a URL
  and availability window but **never a price**
  (`msr-www-sv-buttonwillow.event.jsonld.json`). The JSON-LD `description` is
  truncated ("...").
- **The full organizer description is server-rendered** in the page body under
  "About this event" (both on www and subdomains) — this is where sound
  limits, run groups, passing rules, schedules, and sometimes prices live.
  Quality varies wildly by organizer:
  - HOD (`hookedondriving.motorsportreg.com/events/thankful-for-laguna-seca-90db-...-977807`):
    `"Register Now starting at $574 per day"`, `"EARLY BIRD: Register more
    than 45 days ahead for an automatic $50 discount"`, `"TWO DAY DISCOUNT:
    ... $50 discount"`; sound limit in both the event name ("90db") and prose.
    Sibling events 773207/948007 show the same template with `$349 per day`.
  - PCA CCCR: a prose rate table — `"Rates for Buttonwillow / PCA Member
    $380.00 / Non PCA $395.00.00 / Driving instructors $220.00 / Instruction
    $190.00"` — note the `$395.00.00` typo and that "Instruction $190" is an
    instructed-entry variant, not the base fee. Buried after ~2,000 words of
    sponsor copy with unrelated amounts.
  - Turn8: **only passenger pricing** appears — `"Passenger Fee: $25 BEFORE 10
    AM / $35 AFTER 10 AM"`. A first-dollar heuristic would report $25 as the
    entry fee. Driver fee exists only inside the registration flow. Rich
    deterministic-ish prose for groups: five named run groups with passing
    rules, "single-day ticket ... full-weekend ticket" variants, session
    counts.
  - LightSpeed: `"limited qty earlybird pricing starting $425"` plus per-day
    sound limits in prose (`"11/7 (Sat) Laguna Seca 92Db / 11/8 (Sun) ...
    Unlimited db"`).
  - SpeedSF (`speedsf.motorsportreg.com/events/black-friday-buttonwillow-cw13-...-243736`):
    `"$250 per driver ($25 Early Bird Discount available, ends 3 weeks before
    the event"`; but the Thunderhill West page (`...-620195`) has **no fee at
    all** — same organizer, inconsistent.
  - SCCA TNiA: three-line stub pointing off-site via bit.ly.
- **Package/fee API**: actual registration packages render client-side (Nuxt →
  `api.motorsportreg.com` / AppSync GraphQL) and generally require login to
  enumerate; not available in static HTML. Treat as out of scope rather than
  working around it.
- MSR calendar API
  (`https://www.motorsportreg.com/api/calendar/events/?types=hpde-driver-school%2Copen-track-day&country=US&region=CA...`)
  is public JSON with slug, name, start/end, club, track, city, event type,
  cancelled flag — ideal discovery feed, **no prices** (85 CA events on
  2026-10-19).
- Extraction: **deterministic for identity** (JSON-LD + calendar API),
  **LLM over the SSR "About this event" text for fees/attributes**, with the
  MoneyObservation labeling rules below. Fixtures: `msr-*.about.txt`,
  `msr-pca-cccr-buttonwillow.rates.txt`.

### 5. SCCA Track Night in America — tracknightinamerica.com (first-party)

Page: `https://www.tracknightinamerica.com/events/2010472-track-night-2026-thunderhill-raceway-park-october-22`.
Fetched live 2026-10-19.

- Labeled fields: `Date:`, `Location:`, `Address:`, Register link, then a
  `PRICING` section: `"Advanced, Intermediate and Novice groups / SCCA Member
  Price: $150"`, `"*Additional $25 Weekend Membership required for
  non-members*"`, `"Track Tour Laps and Spectating: FREE!"` — i.e. effective
  non-member price is $175 composed of two labeled parts. Full minute-level
  schedule and course note ("held on the West Course") in body.
- Event URL pattern `tracknightinamerica.com/events/{id}-{slug}`; discoverable
  from `/events` and the sitemap; the MSR listing's bit.ly resolves here.
- **Obstacle (verified)**: server returns an incomplete TLS chain (leaf only;
  GoDaddy G2 intermediate missing), so default curl/python trust stores fail
  with code 60. Fixed correctly by appending the public GoDaddy G2
  intermediate to the CA bundle — no verification bypass. robots.txt allows
  `/events/*`, `Crawl-delay: 10`.
- Extraction: deterministic page sectioning (PRICING heading) + small
  regexes; prices are template-stable across TNiA events. Fixture
  `tnia-thunderhill-oct22.pricing.txt`.

### 6. OnGrid — ongridtrack.com (Squarespace events)

Page: `https://www.ongridtrack.com/event-registration/brp121226`
(Buttonwillow 13CW, 2026-12-12). Fetched live 2026-10-19.

- Event JSON-LD with precise times: `"startDate": "2026-12-12T06:30:00-0800"`,
  `"endDate": "2026-12-12T18:30:00-0800"`, full venue address.
- Driver fee is a four-tier HTML table under an "Event Pricing" header:
  `Early Bird $170 (Ends 10/29/26 ... or 33% of Event Sold)`, `Normal $220`,
  `Late Bird $280`, `Super Late Bird $360 (Ends 12/12/26)`. All tiers are
  driver entry for the same day — the normalized record needs
  tier-conditioned observations, not a single number.
- Event URLs are only linked from the **homepage** "upcoming" block
  (`/event-registration/{code}`); the `/2026` calendar page is a schedule
  image (not parseable). `?format=ical` exists per event but robots disallows
  `/*?format=ical` — use the HTML.
- robots.txt: standard Squarespace; `User-agent: *` allows event pages (the
  AI-crawler UA block list does not apply to this project's fetcher UA).
- Extraction: **deterministic** (JSON-LD + `tftable` pricing table). Fixture
  `ongrid-buttonwillow-121226.pricing.html`.

### 7. NASA SoCal — members.drivenasa.com + nasasocal.com

Pages: `https://members.drivenasa.com/events/5217` (Buttonwillow Oct 10–11,
closed), `https://members.drivenasa.com/events/5501` (Chuckwalla Feb 27–28
2027, opens 2027-01-01); region index `https://members.drivenasa.com/regions/1`.
Fetched live 2026-10-19; robots permissive (nasasocal.com asks Crawl-Delay 30,
honored).

- **Verified limitation**: static event pages contain *no absolute HPDE/TT
  entry prices* — only relative rules (`"Prices for the Race and TT groups
  will increase by $75 ten days prior"`, `"Fees are $100 higher than online
  price when registering at the track"`) and ancillary amounts that are fee
  traps (tech $10, helmet rental $30, logbook $45, banquet $25, transponder
  penalty $50/$100, membership $79). Entry pricing requires the login
  registration flow. Dates, venue, sell-out status per group (`"Saturday &
  Sunday HPDE1 & HPDE2 is sold out"`), and schedule-release policy are
  extractable.
- Extraction: deterministic for identity/dates/status from `/regions/{id}` +
  `/events/{id}`; `price = not_published` with the ancillary amounts kept out
  of driver_entry. Fixture `nasa-drivenasa-5501.excerpt.txt`.

### 8. ClubRegistration.net (POC/PCA-region platform) — verified limitation

`https://clubregistration.net/events/signUp.cfm/event/16623` returns the
logged-out shell with `"Event not found. Please contact the Event Registrar."
Causes ... Event is not yet posted / Event is in the past / Event does not
exist` (capture in `tests/fixtures/live/club-detail.html`). The homepage
(`https://clubregistration.net/`, cached 2026-10-19) exposes club stores and a
login box but **no public event calendar**; event URLs are only reachable with
a driver account. Do not scrape behind login. Treat ClubRegistration-hosted
clubs (e.g., several PCA regions, Just Track It) as *listing-only via their own
club sites*, price `not_published`. Fixture
`clubregistration-event16623.limitation.txt`.

### 9. Hooked On Driving first-party site — hookedondriving.com

`https://www.hookedondriving.com/track-days-schedule/california/` (cached) is a
WordPress schedule that links each event to the MSR subdomain with
`utm_source=www.hookedondriving.com&utm_medium=wordpress_plugin` — it is a
discovery feed only; all event substance lives on
`hookedondriving.motorsportreg.com` (see §4). `/run-groups/` (cached) documents
HOD's group structure for enrichment, not per-event data.

## Where the driver entry fee actually lives (summary)

| Source | Fee location | Machine-labeled? | Currency |
| --- | --- | --- | --- |
| Speed Ventures | `Price:` labeled span on detail page | yes (HTML label) | implicit USD, `$` |
| Speed District | Event Espresso ticket rows (+ unlabeled JSON-LD offers) | yes (ticket name) | explicit `priceCurrency: USD` |
| SoCal Drivers Club | Product JSON-LD + Squarespace variants JSON | yes (sale vs list) | explicit `USD`/`currencyCode` |
| OnGrid | "Event Pricing" HTML tier table | yes (tier + deadline) | implicit USD |
| SCCA TNiA | `PRICING` section on tracknightinamerica.com | yes (member label) | implicit USD |
| HOD / LightSpeed / SpeedSF / PCA | free prose inside MSR "About this event" | **no** — prose only | implicit USD |
| Turn8 / NASA / ClubRegistration / plain MSR listings | registration flow (login) | not public | n/a |

Fee traps verified in the samples (all must stay out of `driver_entry`):
passenger fees as the only visible dollars (Turn8 $25/$35); discounts ($50 HOD,
$25 SpeedSF); ancillary/penalty fees (SV $20 transponder admin, NASA tech $10 /
helmet $30 / transponder $100); camping ($25 SV); membership ($25 SCCA weekend,
$79 NASA); coaching/instruction as separate line (PCA "Instruction $190", SDC
coaching page); half-day products priced below the real full-day entry
(Speed District $300 vs $425); sale vs list (SDC $400 vs $475); malformed
amounts (`$395.00.00`).

## Normalized event schema (confirmed by the samples)

The repo's existing `EventFacts`/`CandidateEvent` + `MoneyObservation`
(`src/ca_hpde_tracker/facts/prices.py`) already match what the sources can
support; this audit validates that shape rather than proposing a new one:

```
Event
  source_id, source_event_id, details_url, registration_url
  title, organizer, venue, track_config        # config: "13CW", "West Course", "CW2"
  start_date, end_date (ISO dates; times only SD/OnGrid have them)
  sound_limit_db: int|null                     # often in TITLE on MSR ("90db", "103db")
  run_groups / passing: str|null               # prose; reliably present on Turn8/TNiA/PCA/HOD
  experience: str|null                         # "all levels" | "High Intermediate and Advanced" ...
  registration_status: Open|Waitlist|Sold Out|Upcoming|Unknown
  cancelled: bool                              # MSR JSON-LD eventStatus; SD eventStatus list
  money_observations: [MoneyObservation]       # amount, currency, category
                                               # (driver_entry|passenger|coaching_addon|discount|
                                               #  deposit|rental|membership*|other|unclear),
                                               # basis (day|weekend|event|session|unknown),
                                               # conditions ("early bird ends 10/29", "SCCA member",
                                               # "sale price, list $475", tier name), evidence quote
  price_projection: min accepted driver_entry + is_floor for "starting at" prose
  evidence: [field, source_url, quote]
```

One addition worth making: a `membership` (or reuse `other` with conditions)
category and a `tier/package label` are needed to represent TNiA ($150 + $25
weekend membership), OnGrid tiers, and PCA member/non-member pairs without
collapsing them into a single number. `is_floor` already covers HOD/LightSpeed
"starting at" prose.

## Recommended extraction architecture

Minimal per-source adapters plus one shared LLM fallback — **not** a general
workflow engine. Deterministic wherever the source gives labels; LLM only where
fees exist solely as organizer prose.

1. **Deterministic adapters** (small, format-anchored, break loudly):
   - `speed_ventures`: bold-label span parser (`Date:|Dates:`, `Price:`, ...);
     price → `driver_entry`, basis per-day-with-note for `Dates:` ranges.
   - `speed_district`: Event JSON-LD for identity + ticket-row parser for
     labeled packages; never use bare JSON-LD offer amounts.
   - `socal_drivers_club`: Product JSON-LD + `variants` JSON (sale/list/stock);
     title parser for date/venue/config.
   - `ongrid` (new, cheap win): homepage upcoming-events links →
     `/event-registration/*`; Event JSON-LD + `Event Pricing` table → tiered
     `driver_entry` observations with deadline conditions.
   - `tnia` (new, cheap win): `/events` index → event pages; `PRICING` section
     regex (member price + weekend-membership adder).
   - `motorsportreg` (discovery + identity): calendar API for the CA universe;
     per-event JSON-LD for dates/venue/geo/status. No fee from these layers.
   - `nasa` (listing-only): `/regions/{id}` + `/events/{id}` for
     dates/venue/sell-out; fees `not_published`.
2. **LLM fallback, narrowly scoped**: runs only on the SSR "About this event"
   text of MSR pages (HOD, LightSpeed, SpeedSF, PCA, Turn8 and other MSR-only
   organizers), emitting `MoneyObservation`s with mandatory verbatim evidence
   quotes and the category/basis enums above. Guardrails the samples prove
   necessary: classify every amount (passenger, discount, membership,
   instruction, camping, penalty) rather than searching for "the price";
   accept `driver_entry` only with an explicit driver/entry/registration
   anchor in the same sentence; tolerate malformed numerals (`$395.00.00`);
   mark "starting at" as `is_floor`; return `not_published` when only
   relative rules exist (NASA) or only passenger fees appear (Turn8).
3. **Authority ordering** when an event is multi-listed: first-party commerce
   page (SDC, SD, SV, OnGrid, TNiA) beats MSR prose beats MSR JSON-LD beats
   calendar API. The SDC Buttonwillow 11/12 event demonstrates why: $495 on
   socaldriversclub.com, nothing on MSR.

## Practical priority fixes

1. **Speed District min-offer bug risk**: ensure the adapter labels packages
   from ticket rows instead of `min(JSON-LD offers)` — otherwise every SD
   two-day event reports the half-day price ($300) as entry.
2. **Add OnGrid + TNiA adapters** — both have labeled, deterministic driver
   fees today and currently sit outside the tracker's fee coverage; TNiA needs
   the GoDaddy-G2 intermediate added to the fetcher's CA bundle (server-side
   chain omission), not `verify=False`.
3. **Speed Ventures `Dates:` plural** — confirm the parser accepts both
   labels; basis for two-day `Price:` should carry a "per-day (implied,
   per-day registration)" condition, not `event`.
4. **SDC sale vs list**: prefer `variants` JSON (`salePrice` + `onSale` +
   stock) over JSON-LD, and keep the list price as a second observation with
   `conditions: "list price"` so sale-end doesn't look like a price hike.
5. **Turn8/NASA negative assertions**: store explicit `not_published` with the
   passenger/ancillary observations categorized, so the UI can say "driver fee
   not published" instead of silently showing a passenger fee.
6. **Sound limits from MSR titles** ("90db", "92db", "103db") are more
   reliable than prose and present on HOD/LightSpeed/Turn8/SpeedSF names —
   worth a title regex before LLM involvement.

## Well-supported event facts (driver entry fee + details)

1. **Speed Ventures @ Streets of Willow, Sat 2026-10-31** — driver entry
   **$340** (labeled `Price:`); configuration "Full Course with Bowl and
   Blowpass CW" (CW2, Turn 9B bypass + skidpad line); all experience levels,
   dedicated first-time driver group with coaching; MyLaps timing; no gate
   fee. Source: https://www.speedventures.com/events/Detail.aspx?id=1038
   (observed 2026-10-19).
2. **Speed District @ Buttonwillow 13CW, 2026-10-31 → 2026-11-01** — labeled
   packages: **$425 full day (either day), $850 both days, $300 half-day
   (1–5pm)**, all USD with validity windows in JSON-LD; 8:00–17:00; "Limited
   to 65 drivers" (page meta description). Source:
   https://speeddistrict.com/eventz/buttonwillow-raceway-13cw-october-31-november-1-2026/
   (observed 2026-10-19).
3. **SoCal Drivers Club @ Chuckwalla CW, Fri 2026-12-04** — driver entry
   **$400 (sale; list $475)**, 39 spots left at observation; 40-car limit,
   ~8h open track, no sessions/run groups, aimed at high-intermediate/advanced;
   coaching sold separately. Source:
   https://www.socaldriversclub.com/event-registration/p/chuckwalla-valley-raceway-cw-dec-4-2026
   (observed 2026-10-19).
4. **SCCA Track Night @ Thunderhill West, Thu 2026-10-22** — **$150 SCCA
   member / +$25 weekend membership for non-members** (≈$175 effective);
   Novice/Intermediate/Advanced groups, evening schedule (gates 12:00, novice
   paced laps 14:00), spectating free. Source:
   https://www.tracknightinamerica.com/events/2010472-track-night-2026-thunderhill-raceway-park-october-22
   (fetched 2026-10-19).
5. **OnGrid @ Buttonwillow 13CW, Sat 2026-12-12** — tiered driver entry
   **$170 early bird (to 10/29 or 33% sold) / $220 normal / $280 late /
   $360 super-late**; 06:30–18:30; 18+ to drive or ride. Source:
   https://www.ongridtrack.com/event-registration/brp121226 (fetched
   2026-10-19).
6. **PCA CCCR @ Buttonwillow Circuit CW, Sat 2026-10-24** — **$380 PCA member
   / $395 non-member** (typo'd "$395.00.00" at source), instructed entry $190,
   instructor entry $220; four run groups with point-by passing (advanced:
   pass anywhere with point-by); EVs excluded; rain or shine. Source:
   https://www.motorsportreg.com/events/cccr-buttonwillow-circuit-10-24-2026-raceway-classic-pca-california-088183
   (observed 2026-10-19).
7. **Hooked On Driving @ Laguna Seca (90 dB), 2026-11-21 → 11-22** — driver
   entry **from $574/day** (floor; "Register Now starting at $574 per day"),
   early-bird −$50 (>45 days out), two-day −$50; lunch included; SA2020+
   helmet; gates 06:30, track 09:00–17:00. Source:
   https://hookedondriving.motorsportreg.com/events/thankful-for-laguna-seca-90db-weathertech-raceway-hooked-on-driving-977807
   (observed 2026-10-19).
