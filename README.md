# ca-hpde-tracker

Upcoming California HPDE and open track days in one filterable schedule, with registration fees, direct links, useful event details, and calendar downloads.

## Run locally

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

Run the commands below from the repository root. The checked-in `public/index.html` and `public/hpde_california.ics` are a ready-to-use snapshot: on another host, open the HTML directly or serve `public/` with a static file server. Reading the snapshot does not require Python, a database, or an API key.

```bash
uv run --env-file .env python main.py --export-ics
```

Open `schedule.html` in a browser. Filtering and downloading a calendar work offline, without a web server. The CLI also prints a chronological Rich table.

```bash
uv run --env-file .env python main.py --region socal --export-ics
uv run --env-file .env python main.py --track willow-streets --days weekend
uv run --env-file .env python main.py --point-by required
uv run python main.py --offline --export-ics
```

All events are included by default. Filters for passing consent, passing areas, and requirements must match the same offered run group. They are not suitability or safety scores.

## OpenAI key

Create an API key at **https://platform.openai.com/api-keys** and add it to a local `.env`:

```bash
test -f .env || cp .env.example .env
```

Edit the existing `.env` without overwriting your configuration:

```dotenv
OPENAI_API_KEY=your_actual_key_here
```

Use `uv run --env-file .env …` to load it. A bare `uv run` does not automatically load this file. API billing is separate from a ChatGPT subscription. Never put the real key in this README or public output.

## How records are built

1. Source-specific connectors collect dates, venue/layout, organizer, and registration links.
2. Clearly labeled fees are parsed directly where the source format supports it.
3. One cached OpenAI Responses extraction per changed event reads its detail page and relevant linked rules. It returns driver-entry fees/package options, a brief summary, offered groups, and practical details with source quotes.
4. Source checks reject unrelated passenger/add-on/deposit/discount/MSRP amounts. Missing data stays missing rather than guessed.
5. The last useful event record survives API errors, temporary gaps, and model-setting changes. Its source-check date remains visible; a changed configuration does not erase its fees or rules.

AI is an enrichment aid, **not a publication gate**. Decisions and the earlier job/field-state machinery remain available internally, but the normal schedule/public build does not wait for a second model verdict or a queue review state before showing useful sourced details. Internal warnings and raw extraction data are not included in the public build.

Valid day/weekend/member/group options stay visible instead of collapsing into a misleading cheapest price. A fee marked “From” stays a floor. Registration status and group availability are separate from whether a fee is listed.

The default API allowance is configurable with `CA_HPDE_LLM_MAX_CALLS`, `CA_HPDE_LLM_BUDGET_USD`, and `CA_HPDE_ENRICHMENT_MAX_EVENTS`. These are per-run controls, not provider billing caps. Increase them deliberately for a catch-up run. `.env.example` documents model and price settings. The current record model is `gpt-6-luna`; no API key is sent to visitors' browsers.

## Public static build

Generate only the shareable files under `public/`:

```bash
# Cached records only; no API calls:
uv run python -m ca_hpde_tracker.publish

# Improve retained event records with public detail pages and OpenAI, then publish:
uv run --env-file .env python -m ca_hpde_tracker.publish --enrich
```

Run `main.py` first when you want fresh source schedule discovery; the publisher uses retained event identities. For an explicitly clean collection (empty event, page, and AI caches), run:

```bash
uv run --env-file .env python -m ca_hpde_tracker.clean_collect --yes
```

This collects into a new sibling cache directory, checks for useful events from at least three sources, preserves unambiguous calendar IDs by registration URL/date/track, archives the old app state, then publishes. It does not remove `.env`, code, or hosting configuration. Failed collection leaves the active state and public build intact; failed publication retains the previous build. Archives stay local beside the cache directory and are never read by discovery. Coverage is not guaranteed by the activation check; inspect source health locally. Public publishing creates only:

- `public/index.html` — sanitized filterable dashboard with embedded calendar download.
- `public/hpde_california.ics` — all upcoming calendar entries.

`.env`, SQLite databases, diagnostics, API usage, model warnings, rejected proposals, and raw local extraction state are not web-served. Keep `.env`, `review.json`, and the project directory outside any nginx document root.

Publication is staged; nginx reads complete static files. Visitors do not trigger scraping or API calls. The hosted page remains available independently of the Python process. Refresh is currently manual: no autonomous recurring paid extraction is installed.

## nginx and Tailscale Funnel

```bash
docker compose -f deploy/compose.yaml up -d
docker exec ca-hpde-tracker-nginx nginx -t
tailscale funnel --bg --https=8443 --yes http://127.0.0.1:8788
```

The unprivileged nginx container is restart-managed (`unless-stopped`), read-only, bound only to `127.0.0.1:8788`, and mounts only `public/` plus its nginx configuration. Docker must be enabled at boot. nginx allows `/`, `/index.html`, and `/hpde_california.ics`; other paths return errors, not directory listings.

Funnel intentionally uses a **separate public HTTPS port 8443**, leaving this host's existing private Tailscale routes on 443/8444 untouched. Funnel requires the node to be approved by the tailnet's policy/admin. Once approved and enabled, the expected page is:

`https://thursday.tail1a65ff.ts.net:8443/`

This is a **public URL**, not authentication: anyone who reaches it may view the static schedule. The machine name is specific to this installation. Verify actual status with `tailscale funnel status` before sharing.

To stop only this publication route, without resetting other Tailscale services:

```bash
tailscale funnel --https=8443 off
docker compose -f deploy/compose.yaml down
```

Do not use `tailscale serve reset` or `tailscale funnel reset` on a machine that hosts other routes.

## Sources

- Organizer-first discovery by default; broad MotorsportReg and ClubRegistration discovery are opt-in through `CA_HPDE_SOURCES`. Organizer-linked MSR checkouts remain supported.
- Speed Ventures — direct schedule and details.
- Speed District — direct registration pages.
- SpeedSF — direct schedule and linked registration pages.
- Hooked On Driving — California schedule and linked run-group policies.
- SoCal Drivers Club / SDC — direct schedule and products, including dedicated instructional days.
- Curated official calendars: Track Night in America, SCCA San Diego, OnGrid, LightSpeed, Turn8, DriveTrackTime, Open Track Racing, TrackMasters, Golden Gate Lotus, PCA Central Coast/Golden Gate, POC, Audi clubs, NASA SoCal, and Serge. Some calendars currently yield no accessible upcoming car events; local health warnings identify unconfirmed coverage rather than declaring those calendars empty.
- Public ClubRegistration event links for the configured PCA regions and POC. Its searchable index requires login; supply public links with `CA_HPDE_CLUB_URLS`. Club events found through other sources still appear.

Coverage is not guaranteed complete. Source access follows robots rules, public-only URLs, pacing, and local caching. Login/CAPTCHA bypass is not implemented. The [source-format audit](docs/research/2026-10-19-event-source-format-audit.md) inspected **28 event-detail pages across 11 organizers and 8 platforms**, identifying labeled fee fields, ticket packages, sale/member rates, and genuinely hidden prices. Its raw excerpts are test fixtures, never runtime events.

## Calendar

Use **Download calendar · N** for exactly the current filtered event selection, or import `hpde_california.ics` into Google Calendar. Files use stable UIDs and correct multi-day dates. A hosted ICS can also be subscribed to by URL, but Google decides its refresh cadence. File imports are snapshots and may not update/delete earlier imports reliably.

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

Tests are offline and use no paid API calls. Local state defaults to `~/.cache/ca-hpde-tracker`; preserve it to keep calendar identity history. Technical diagnostics remain local. See `docs/verification.md` and `docs/source-audit.md` for historical findings and limitations.
