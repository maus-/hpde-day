# ca-hpde-tracker

A local California HPDE / open-track-day schedule, with a Rich terminal view, a single-file interactive dark dashboard, and ICS export. **All events are shown by default.** Filter by published passing rules and experience requirements, with separate facts for each run group.

The schedule now separates published facts, information absent from checked sources, conflicting information, pending work, and inaccessible sources. A quiet dash in the table is not permission, a zero-dollar price, or proof that registration is closed.

## Run

Python 3.12+ and [uv](https://docs.astral.sh/uv/) on Linux/macOS:

```bash
uv run python main.py --region socal --export-ics
```

`uv run` installs locked dependencies automatically. Also available as `uv run ca-hpde-tracker`. After installation in your virtualenv, `python main.py` works directly.

Outputs in the current directory:

- **schedule.html** — open directly in a browser; no server, CDN, build step, or internet required for filtering or calendar downloads. Contains the full upcoming dataset, with CLI filters selected initially. Reset filters to see other events.
- **hpde_california.ics** — generated with `--export-ics`, reflecting the CLI selection.
- **review.json** — source status, extraction problems, and unresolved evidence/conflicts.

```bash
uv run python main.py --open
uv run python main.py --offline --region norcal --hide-strict-sound
uv run python main.py --track willow-streets --track buttonwillow-circuit --days weekend
uv run python main.py --porsche --search orange --export-ics
uv run python main.py --point-by required --passing-zones straights --export-ics
uv run python main.py --point-by required --requirement solo_signoff
uv run python main.py --sources speed_ventures,socal_drivers_club
uv run python main.py --output-dir output --cache-dir .cache/tracker
uv run --env-file .env python main.py --enrich-only --export-ics
uv run python main.py --enrichment-status
uv run --env-file .env python main.py --retry-enrichment
```

`--refresh` revalidates public documents; unchanged content still reuses model extraction. `--offline` reads the retained normalized schedule without HTTP or OpenAI calls; it cannot create a schedule before the first collection. These flags are mutually exclusive. `--help` lists every option.

### Filter and download in the browser

Use **Filters → Organizers** to select groups, then combine that selection with region, tracks, passing rules, published entry requirements, PCA/POC, sound, days, and search. Secondary filters start collapsed on mobile so events and registration links are visible immediately. Active filter chips can be removed individually. Speed SF is grouped as **SpeedSF**, and SDC as **SoCal Drivers Club**.

**Passing consent and passing areas are separate filters.** A point-by may be required even when passing is allowed anywhere. All rule filters must match the **same run group**; the table names the matching group. Explicit date-specific rules also have to match the selected days. Unverified policies are not treated as permission to pass.

Open **Details** for group differences, conditions, availability, and fee basis. Shared passing rules appear once with their group count; this does not combine those groups' different requirements. **Sources & verification** contains check times, links, and quotes. Rejected proposals and machine fields remain under **Raw extraction (technical)**.

Click **Download calendar · N** to download `hpde_california.ics` containing exactly the matching desktop rows or mobile cards, in their displayed order. The button is disabled when nothing matches. Calendar entries use the CLI serializer with stable UIDs, escaped text, and correct multi-day end dates. **Reset filters** clears all selections.

Browser exports contain visible upcoming, non-canceled events. The CLI export can also include known cancellation notices. Neither filtered export automatically deletes events previously imported into Google Calendar.

## Set up your OpenAI API key

1. Create a key at **https://platform.openai.com/api-keys**. Your OpenAI API project needs API billing/credits; a ChatGPT subscription does not supply API credits.
2. From the project directory, create a local configuration file **only if you do not already have one**:

   ```bash
   test -f .env || cp .env.example .env
   ```

3. Open `.env` in your editor and set the first line to your actual key:

   ```dotenv
   OPENAI_API_KEY=your_actual_key_here
   ```

   `.env` is ignored by Git. Keep the key there, not in the README or generated HTML. If you already added the key, skip these setup steps.

4. Run with the environment file loaded explicitly:

   ```bash
   uv run --env-file .env python main.py --export-ics
   ```

   Without `--env-file .env`, the key must already be exported in your shell. A bare `uv run` does not automatically load this project's `.env`.

Without a key, conventional scrapers and previously enriched records still work. Newly collected rules remain **unverified**. `--offline` makes no OpenAI or source requests.

### What OpenAI does

After collection and deduplication, SQLite queues document refresh, event extraction, policy extraction, and field corroboration. Successful **Responses structured extraction** is saved before **Decisions** checks, so reaching a budget limit does not force extraction to start again. Bounded individual claim checks also reuse successful cached results. Readable briefs are assembled from accepted facts, not a free-form suitability recommendation.

Linked organizer policies are versioned by organizer, URL, content hash, and semantic configuration. Their extraction can be reused by multiple events. Inheritance requires an explicit event link and quoted evidence that the event offers the named groups; an organizer name or generic catalog alone does not establish applicability. Event-specific rules take precedence for their scope. General policy reuse never asserts that seats are available.

This is not a driver-suitability or safety score. No prior-experience requirement is inferred from labels such as “Green,” a vehicle requirement, or an organizer's reputation. Unverified, contradictory, or weakly corroborated fields stay unverified. General organizer policies do not establish seat availability.

The [Decisions API](https://developers.openai.com/api/docs/guides/decisions) is a public-beta endpoint, `POST /v1/decisions`, using `gpt-6-luna`. Its default corroboration cutoff is configurable; model confidence is not proof. When Decisions is enabled but unavailable or over budget, proposed claims remain unverified and are kept only in technical evidence; the base event stays visible. Set `CA_HPDE_DECISIONS_ENABLED=false` to explicitly use only Responses plus local quote/type validation.

| Setting | Default | Purpose |
|---|---|---|
| `CA_HPDE_RULES_MODEL` | `gpt-6-luna` | Structured run-group rule extraction |
| `CA_HPDE_DECISIONS_MODEL` | `gpt-6-luna` | Per-claim corroboration |
| `CA_HPDE_DECISIONS_MIN_CONFIDENCE` | `0.85` | Baseline acceptance cutoff, not a calibrated safety guarantee |
| `CA_HPDE_OPENAI_MODEL` | `gpt-4.1-mini` | Fallback discovery from irregular text, images, PDFs |
| `CA_HPDE_LLM_MAX_CALLS` | `10` | Shared total for all Responses and Decisions calls per run |
| `CA_HPDE_LLM_BUDGET_USD` | `2` | Local estimated reservation budget per run |
| `CA_HPDE_DISCOVERY_LLM_MAX_CALLS` | `2` | Discovery calls before reserving the remaining allowance for rules |
| `CA_HPDE_ENRICHMENT_MAX_EVENTS` | `10` | Maximum events attempted for enrichment per run |
| `CA_HPDE_ENRICHMENT_MAX_CLAIMS` | `40` | Maximum durable jobs claimed per run, including model-free work |

Budgets are estimates, not provider billing caps. API retries are disabled; document size, page counts, and output tokens are bounded. Rules caching keys include event context, source content, models, schema, prompt version, and Decisions settings. Unchanged content can reuse its result on later days. Changed source content invalidates previously published rule filters. Cached rule facts with unchanged context retain the event's calendar UID.

Budget-held/API-unavailable rule checks are retried on the next eligible run, even within the document cache TTL. Changing extraction models or Decisions settings requires rechecking prior claims. If you customize those settings in `.env`, load that same file for offline commands as well.

At these defaults, only part of a large schedule may be enriched in one run. Existing listings remain visible, with **Rules not yet verified** where appropriate. Subsequent runs reuse fresh reports and work on remaining events within the same limits. Increase call/event limits deliberately if you want more coverage per run.

### Resume enrichment and inspect progress

- `--enrich-only`: work on retained events without re-running source schedule discovery. It may fetch their allowed public detail/policy documents.
- `--enrichment-status`: read queue/coverage state without HTTP, API calls, artifact writes, or creating a missing database. A legacy database is reported as awaiting migration.
- `--retry-enrichment`: explicitly requeue held/retry work within ordinary budgets. It cannot be combined with `--offline` or status mode. Missing prerequisites remain unavailable.
- `--enrich-only --offline`: render retained facts and coverage without claiming jobs or spending.

Temporary errors wait between retries; blocked/review jobs do not continuously occupy the ready queue. Expired worker leases can be recovered after interruption, and late workers cannot overwrite a newer result. New ready extraction/classification work and older jobs share a persisted fairness schedule. The queue is local and only runs when invoked—there is no background spending service.

Coverage is processing coverage, not a promise that the publisher states every field. Diagnostics distinguish completed checks, pending work, unavailable sources, and field availability. A usable price can be shown while policy work remains pending. Default call/cost caps are shared by discovery and enrichment, not reset per stage.

### Entry-price meaning

Passenger fees, optional coaching, deposits, discounts, merchandise/rentals, and vehicle MSRP restrictions are not driver-entry prices. The first dollar amount on a page is no longer automatically published. Valid entry prices retain their day/weekend/member/package basis; incomparable options do not become a misleading cheapest scalar. Price sorting puts missing/noncomparable scalars last.

The database migration retains original source records and event/calendar IDs, but quarantines legacy prices that lack semantic support. This can temporarily reduce the number of displayed prices. The original snapshot is not silently rewritten as verified. Do not delete the cache to “fix” unknown prices; resume enrichment instead.

Documented standard prices checked on 2026-10-19: Luna Responses $0.10 input / $0.50 output per million tokens; Luna Decisions $0.10 per million input tokens with no output/cache charges; GPT-4.1 Mini Responses $0.40 input / $1.60 output. Pricing may change. Custom Responses models require explicit `CA_HPDE_INPUT_PRICE` / `CA_HPDE_OUTPUT_PRICE` for discovery, or `CA_HPDE_RULES_INPUT_PRICE` / `CA_HPDE_RULES_OUTPUT_PRICE` for rule extraction. Decisions input pricing is configurable with `CA_HPDE_DECISIONS_INPUT_PRICE`.

## Sources and coverage

| Source ID | Discovery |
|---|---|
| `motorsportreg` | Verified statewide public calendar query, HPDE/Open Track, CA/US; canonical-venue validation |
| `speed_ventures` | Public schedule and event detail pages |
| `speed_district` | Public event registration cards; annual table parser |
| `speedsf` | Current schedule discovered from homepage; direct MSR registration links |
| `hooked_on_driving` | California direct schedule and registration details |
| `socal_drivers_club` | Official schedule and event-registration products, including Beginner Days |
| `clubregistration` | Public event-table parser; **public searchable index unavailable**. Supply public URLs using `CA_HPDE_CLUB_URLS` |

ClubRegistration is scoped to PCA Orange Coast, Los Angeles, San Diego, Santa Barbara, Central Coast, Golden Gate, Diablo, and POC. Login-only discovery is intentionally unavailable. PCA/POC listings found through MSR still appear. Coverage is not guaranteed complete, even when other sources succeed. See [source audit](docs/source-audit.md).

HTTP access uses a 12-hour SQLite/content-file cache, public-IP-pinned connections, robots policy, one request per host at a time, at least two seconds between requests, finite retries/timeouts, and bounded pagination/bytes/detail pages. Defaults: 10 list pages, 40 detail pages/source, 10 MiB/document, 50 MiB/source. Throttling with Retry-After defers work. Failures retain old observations with stale labels. Sources run sequentially to avoid bursts on shared registration hosts.

The optional Playwright dependency is available via `uv sync --extra browser`, but runtime browser rendering currently reports unsupported rather than bypassing access controls. The inspected sources use public HTML/JSON, so normal collection does not require a browser.

## Meaning of the data

- **Passing and requirements:** published group-specific facts, not a recommendation or guarantee of eligibility. Point-by consent and passing areas are independent. Coaching and group availability are supporting details.
- **Unknown:** missing or conflicting evidence, never an inferred negative. A registration URL does not establish Open status.
- **Price:** a supported driver-entry offer, with its published package basis. A dash means no comparable validated scalar; check Details/original registration for options. Never interpret a passenger fee, discount, deposit, or vehicle value as entry.
- **Sound:** event-specific dB only. Hiding strict ≤92 dB days leaves unknown limits visible.
- **PCA/POC:** organizer affiliation, not a Porsche-only vehicle restriction.
- **Layouts:** Classic vs Circuit, Big Willow vs Streets, Thunderhill East/West/5-Mile. Unspecified/mixed layouts are not silently defaulted.
- **Venue metadata:** canonical names, layouts, regions, and official links. There is no home ZIP, mileage, drive-time estimate, or subjective run-off rating. See [venue metadata](docs/venue-metadata.md).
- **Dates:** California-local upcoming cutoff; multi-day events remain visible through their inclusive end date. Weekend/weekday filters match any qualifying day in the range.
- **Stale/unconfirmed:** last-known events retained through source failures or disappearance; absence is not cancellation. Explicit cancellation is retained for calendar updates and excluded from the schedule table. Previously cached beginner labels are discarded; they are not converted into passing rules.

The old `--novice` flag has been retired. Use `--point-by`, `--passing-zones`, and `--requirement` for the specific published conditions you want to see.

SQLite state defaults to `~/.cache/ca-hpde-tracker` (override `--cache-dir` or `CA_HPDE_CACHE_DIR`). Event UIDs persist there. Removing this directory resets identity history. Outputs are staged before publication; atomic file replacement protects each file. A whole artifact set is not a filesystem transaction. Advisory locks prevent simultaneous CLI publishers using the same output/cache path.

## Google Calendar

Import `hpde_california.ics` through Google Calendar's **Settings → Import & export**. Events are all-day entries with stable UIDs and an exclusive next-day end. Importing a file is a snapshot; repeated imports may not update/delete prior imported events as expected.

Subscription requires hosting the refreshed ICS at a stable publicly reachable URL and subscribing via **Other calendars → From URL**. This project does not provide hosting. Local files cannot be subscribed to by Google Calendar. Exported known cancellations carry `STATUS:CANCELLED`; filtering an event out is not a deletion notice.

## Development

```bash
uv sync --extra dev
uv run playwright install chromium
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv build
```

Tests use public-response fixtures and explicit test-only examples. No paid OpenAI calls or live source requests occur in the normal test suite. Browser tests exercise offline filtering, safe rendering, mobile overflow, and Python/JavaScript parity.

See [verification record](docs/verification.md) for live results, independent-review fixes, and remaining limitations. A partial detail page leaves unknown fields and warnings; it does not make newly fetched listing data stale. Calendar assets that cannot be extracted still make discovery partial.

The fact/queue migration is additive (schema version 3). Existing version-2 observations, cancellations, health records, and UIDs are retained. Back up `events.sqlite3` before upgrading an important personal schedule. Status-only mode does not migrate; an ordinary collection/enrichment command does. Source restrictions and ClubRegistration discovery limitations are unchanged.

### Code map

`models.py` and `venues.py` define event and venue contracts; `fetch.py` / `cache.py` control access; `extraction/` handles bounded documents, structured Responses extraction, and Decisions corroboration; `enrichment.py` collects linked rule documents; `rules.py` produces readable fact summaries; `sources/` contains the seven adapters; `normalize.py` / `reconcile.py` / `repository.py` retain source evidence and stable identities; `filters.py` drives same-group selection; `outputs/` and `templates/` produce terminal, HTML, and ICS; `cli.py` orchestrates a run.
