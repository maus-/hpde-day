# ca-hpde-tracker

A local California HPDE / open-track-day schedule, with a Rich terminal view, a single-file interactive dark dashboard, and ICS export. **All experience levels are shown by default.** The novice filter requires explicit instruction evidence; unknown is not treated as no.

## Run

Python 3.12+ and [uv](https://docs.astral.sh/uv/) on Linux/macOS:

```bash
uv run python main.py --region socal --novice --export-ics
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
uv run python main.py --sources speed_ventures,socal_drivers_club
uv run python main.py --output-dir output --cache-dir .cache/tracker
```

`--refresh` revalidates public documents; unchanged content still reuses model extraction. `--offline` reads the retained normalized schedule without HTTP or OpenAI calls; it cannot create a schedule before the first collection. These flags are mutually exclusive. `--help` lists every option.

### Filter and download in the browser

Open **Organizers** to select one or more groups, then combine that selection with region, tracks, instruction, PCA/POC, sound, days, and search. Speed SF is grouped as **SpeedSF**, and SDC as **SoCal Drivers Club**. The organizer list reflects events in this schedule; the existing PCA/POC toggle covers both club types.

Click **Download filtered calendar (.ics)** to download `hpde_california.ics` containing exactly the matching table rows, in their displayed order. The button shows the export count and is disabled when nothing matches. Calendar entries use the same serializer as the CLI, including stable UIDs, escaped text, and correct multi-day end dates. **Reset filters** clears organizer selections too.

Browser exports contain visible upcoming, non-canceled events. The CLI export can also include known cancellation notices. Neither filtered export automatically deletes events previously imported into Google Calendar.

## OpenAI extraction

Export `OPENAI_API_KEY` to enable fallback extraction for irregular text, schedule images, and PDFs. Optional `.env` loading:

```bash
cp .env.example .env
# Edit .env, then:
uv run --env-file .env python main.py --export-ics
```

Without a key, conventional parsers and cached results still work; sources needing model extraction show a warning. Public calendar/flyer assets are sent only when their URL/description identifies relevant schedule material. Ordinary event photography is not indiscriminately processed.

Default model: `gpt-4.1-mini`, verified against OpenAI's model documentation on 2026-10-19. It accepts images and Responses structured outputs. Change with `CA_HPDE_OPENAI_MODEL`. A custom model requires `CA_HPDE_INPUT_PRICE` and `CA_HPDE_OUTPUT_PRICE` in USD per million tokens. The default documented rates are $0.40 / $1.60.

Calls are limited to 10 per run and a **local estimated** $2 reservation budget (`CA_HPDE_LLM_MAX_CALLS`, `CA_HPDE_LLM_BUDGET_USD`). This is not a provider billing cap: model rates can change. API retries are disabled. Text, page, image, and output-token limits bound each call. Cached extraction includes content/context/model/schema/prompt identity. No model receives tools or credentials in its prompt.

## Sources and coverage

| Source ID | Discovery |
|---|---|
| `motorsportreg` | Verified public calendar endpoint, HPDE/Open Track, CA, 500-mile radius around Aliso Viejo; canonical-venue validation |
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

- **Novice-friendly:** explicit novice acceptance. **Instruction available:** separately evidenced coaching/classroom/in-car/lead-follow instruction. Offering instruction does not guarantee seats or that optional coaching is included in the base price. Group sold-out notes remain visible.
- **Unknown:** missing or conflicting evidence, never an inferred negative. A registration URL does not establish Open status.
- **Price:** published base/starting fee where obtainable; consult package notes for daily/weekend, member, and coaching options.
- **Sound:** event-specific dB only. Hiding strict ≤92 dB days leaves unknown limits visible.
- **PCA/POC:** organizer affiliation, not a Porsche-only vehicle restriction.
- **Layouts:** Classic vs Circuit, Big Willow vs Streets, Thunderhill East/West/5-Mile. Unspecified/mixed layouts are not silently defaulted.
- **Travel:** coarse planning estimates from Aliso Viejo, not live routing. **Beginner run-off ratings remain Unknown** where no independent assessment has been verified. See [venue metadata](docs/venue-metadata.md).
- **Dates:** California-local upcoming cutoff; multi-day events remain visible through their inclusive end date. Weekend/weekday filters match any qualifying day in the range.
- **Stale/unconfirmed:** last-known events retained through source failures or disappearance; absence is not cancellation. Explicit cancellation is retained for calendar updates and excluded from the schedule table.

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

`models.py` and `venues.py` define event and venue contracts; `fetch.py` / `cache.py` control access; `extraction/` handles bounded documents and OpenAI; `sources/` contains the seven adapters; `normalize.py` / `reconcile.py` / `repository.py` retain source evidence and stable identities; `filters.py` drives selection; `outputs/` and `templates/` produce terminal, HTML, and ICS; `cli.py` orchestrates a run.
