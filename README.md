# ca-hpde-tracker

A local California HPDE / open-track-day schedule, with a Rich terminal view, a single-file interactive dark dashboard, and ICS export. **All events are shown by default.** Filter by published passing rules and experience requirements, with separate facts for each run group.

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
```

`--refresh` revalidates public documents; unchanged content still reuses model extraction. `--offline` reads the retained normalized schedule without HTTP or OpenAI calls; it cannot create a schedule before the first collection. These flags are mutually exclusive. `--help` lists every option.

### Filter and download in the browser

Open **Organizers** to select one or more groups, then combine that selection with region, tracks, passing rules, published entry requirements, PCA/POC, sound, days, and search. Speed SF is grouped as **SpeedSF**, and SDC as **SoCal Drivers Club**. The organizer list reflects events in this schedule; the PCA/POC toggle covers both club types.

**Passing consent and passing areas are separate filters.** A point-by may be required even when passing is allowed anywhere. All rule filters must match the **same run group**; the table names the matching group. Explicit date-specific rules also have to match the selected days. Unverified policies are not treated as permission to pass.

Open **Event brief & sources** for a readable group-by-group summary. **Sources & verification** contains human-readable check times, links, and supporting quotes. Machine fields and timestamps are tucked into **Raw extraction (technical)**.

Click **Download filtered calendar (.ics)** to download `hpde_california.ics` containing exactly the matching table rows, in their displayed order. The button shows the export count and is disabled when nothing matches. Calendar entries use the same serializer as the CLI, including stable UIDs, escaped text, and correct multi-day end dates. **Reset filters** clears organizer selections too.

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

After collection and deduplication, the tracker reads the event's public detail page and up to two explicitly linked rules/run-group pages. **Responses structured outputs** extracts group-specific facts with quoted evidence. Local validation checks quotes and group names against the supplied documents. **Decisions** then corroborates group applicability and each rule/requirement independently; a rejected requirement does not hide an otherwise supported passing rule. Readable briefs are assembled from accepted facts.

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

Budgets are estimates, not provider billing caps. API retries are disabled; document size, page counts, and output tokens are bounded. Rules caching keys include event context, source content, models, schema, prompt version, and Decisions settings. Unchanged content can reuse its result on later days. Changed source content invalidates previously published rule filters. Cached rule facts with unchanged context retain the event's calendar UID.

Budget-held/API-unavailable rule checks are retried on the next eligible run, even within the document cache TTL. Changing extraction models or Decisions settings requires rechecking prior claims. If you customize those settings in `.env`, load that same file for offline commands as well.

At these defaults, only part of a large schedule may be enriched in one run. Existing listings remain visible, with **Rules not yet verified** where appropriate. Subsequent runs reuse fresh reports and work on remaining events within the same limits. Increase call/event limits deliberately if you want more coverage per run.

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
- **Price:** published base/starting fee where obtainable; consult package notes for daily/weekend, member, and coaching options.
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

### Code map

`models.py` and `venues.py` define event and venue contracts; `fetch.py` / `cache.py` control access; `extraction/` handles bounded documents, structured Responses extraction, and Decisions corroboration; `enrichment.py` collects linked rule documents; `rules.py` produces readable fact summaries; `sources/` contains the seven adapters; `normalize.py` / `reconcile.py` / `repository.py` retain source evidence and stable identities; `filters.py` drives same-group selection; `outputs/` and `templates/` produce terminal, HTML, and ICS; `cli.py` orchestrates a run.
