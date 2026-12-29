# ca-hpde-tracker

Upcoming West Coast HPDE and open track days — California, Oregon, Washington, Nevada and Arizona — in one filterable schedule, with registration fees, direct links, useful event details, and calendar downloads.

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

Publication is staged; the host serves complete static files. Visitors do not trigger scraping or API calls. The hosted page remains available independently of the Python process.

## Scheduled refresh and hosting

The public site is **https://hpde.day/**, served by GitHub Pages. It is rebuilt every Monday and Thursday, either by a timer on a machine you control or by a GitHub Actions workflow. Both restore the same saved state, run the same scripts and save the same way, so the refresh can move between them at any time. Only one should be on a schedule at once.

### From your own machine (current)

Three organizer sites (Speed District, NASA's member site and Audi Club NA) refuse requests from GitHub's hosted runners, so the refresh currently runs from a home connection. [`scripts/local_refresh.sh`](scripts/local_refresh.sh) restores the state, runs the refresh, saves the state, and pushes the built page to the `published` branch; [`.github/workflows/deploy-page.yml`](.github/workflows/deploy-page.yml) deploys whatever is pushed there. The systemd user units in [`deploy/systemd/`](deploy/systemd/) run it at 05:17 local time.

One-time setup:

```bash
mkdir -p ~/.config/schedule-refresh ~/.local/share/schedule-refresh
git clone https://github.com/maus-/hpde-day.git ~/.local/share/schedule-refresh/site
ssh-keygen -t ed25519 -N '' -f ~/.config/schedule-refresh/state_key   # add as a write deploy key on the state repository
ssh-keygen -t ed25519 -N '' -f ~/.config/schedule-refresh/page_key    # add as a write deploy key on this repository
cp deploy/systemd/schedule-refresh.* ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now schedule-refresh.timer
loginctl enable-linger "$USER"   # so the timer runs without a login session
```

`~/.config/schedule-refresh/refresh.env` (mode 600) holds `STATE_REPOSITORY` and `PAGE_REPOSITORY` (SSH URLs), `STATE_KEY` and `PAGE_KEY` (the key files), `OPENAI_API_KEY`, and optionally the ceilings `LLM_MAX_CALLS`, `LLM_BUDGET_USD` and `ENRICHMENT_MAX_EVENTS` and the visit counter's `GOATCOUNTER_SITE`. The `github-pages` environment must allow the `published` branch to deploy (repository Settings, Environments).

```bash
systemctl --user start schedule-refresh.service     # refresh now
systemctl --user list-timers schedule-refresh.timer # next run
journalctl --user -u schedule-refresh.service -e    # what the last run did
cat ~/.local/share/schedule-refresh/last-summary.md # per-source health of the last run
```

The job runs its own checkout, which the service brings to `origin/main` before each run, so only pushed code runs unattended. A failed run pushes nothing and is retried twice, half an hour apart.

### From GitHub Actions

[`.github/workflows/refresh.yml`](.github/workflows/refresh.yml) does the same on a hosted runner, at 13:17 UTC and on demand. It is disabled while the timer above is in use (`gh workflow enable refresh.yml` turns it back on; stop the timer first with `systemctl --user disable --now schedule-refresh.timer`). Organizers that refuse hosted runners go stale under it.

Each run, wherever it happens, restores the pipeline state, runs [`scripts/refresh.sh`](scripts/refresh.sh) (collection with `main.py`, then the publisher on retained records), saves the state with [`scripts/save_state.sh`](scripts/save_state.sh), and deploys `public/`. A workflow run shows a per-source health table on its run page.

- **Failure leaves the site alone.** The page is deployed only after collection, publication and the state save all succeed. A failed or cancelled run deploys nothing, so the previous page stays up. GitHub emails the account that last edited the schedule when a scheduled workflow run fails; a failed timer run shows only in `systemctl --user status schedule-refresh.service`.
- **State lives in a private repository** named by the `STATE_REPOSITORY` repository variable, written by the workflow with a deploy key held in the `STATE_DEPLOY_KEY` secret. It holds the SQLite databases and fetched page bodies that calendar IDs and cached extraction depend on. An Actions cache is evicted after seven unused days and artifacts expire; a repository is not, and a missing state stops the run instead of silently starting over. Each save replaces the branch with one new commit and keeps the five newest as `snapshots/*` branches, so growth is bounded and a bad run can be rolled back by pointing `main` at an earlier snapshot. The latest collection report is saved there as `report/review.json`.
- **The hosted state is the canonical one.** A local run against `~/.cache/ca-hpde-tracker` does not see events first discovered by the workflow and would mint different calendar IDs for them. To work on the hosted state, clone the state repository and set `CA_HPDE_CACHE_DIR` to its `cache/` directory.
- **Paid extraction** happens once per run during collection. The workflow takes the key from the `OPENAI_API_KEY` repository secret and its ceilings from the repository variables `LLM_MAX_CALLS`, `LLM_BUDGET_USD` and `ENRICHMENT_MAX_EVENTS` (60 calls, 2 USD and 60 events when unset); the timer takes both from `refresh.env`. Either way the run fails without saving or deploying if the key ever appears in generated files.
- **Visit counting is off unless a site code is set.** With `GOATCOUNTER_SITE` (the `code` in `code.goatcounter.com`) in `refresh.env`, or as a repository variable for the workflow, the published page reports one page view per load, each Register click by organizer, and each calendar download to [GoatCounter](https://www.goatcounter.com/). It sets no cookie and loads no external script: a few inline lines request the counter's pixel, and the page's content policy allows images from that one host and nothing else. Without the setting the page contacts no other host. The copy behind `deploy/nginx.conf` keeps the stricter header policy, so it never counts.
- **Response headers.** GitHub Pages cannot send the headers `deploy/nginx.conf` sets, so the page carries the same Content-Security-Policy and referrer policy in `<meta>` tags. `frame-ancestors` and `X-Frame-Options` have no `<meta>` form and are not enforced on Pages.
- **Staying enabled.** GitHub disables workflow schedules in public repositories after 60 days without repository activity; each scheduled workflow run re-enables the workflow to reset that timer. The machine timer has no such limit.

The custom domain is set in the repository's Pages settings, not by a `CNAME` file. DNS for `hpde.day` at the registrar: four `A` records for `@` (`185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`), four `AAAA` records for `@` (`2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153`), and a `CNAME` for `www` pointing at the account's `github.io` host.

The checked-in `public/` files are a snapshot from the last manual commit; neither refresh commits builds back to `main`, so the hosted copy is the current one.

## nginx and Tailscale Funnel (local alternative)

This serves the `public/` directory of a local checkout from this machine. It shows whatever was last published locally, not the scheduled build.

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

- Regions: Northwest (WA, OR), NorCal, SoCal and Southwest (NV, AZ). `--region northwest|norcal|socal|southwest` filters the CLI; the page remembers the region a visitor last chose.
- California is organizer-first: only the organizers listed below are collected. For Oregon, Washington, Nevada and Arizona, which have no curated organizer list, the public MotorsportReg listing is read in full, minus clubs that already have a connector here. Setting `CA_HPDE_SOURCES=motorsportreg` reads that listing for all five states instead; ClubRegistration stays opt-in.
- Where an organizer registers on MotorsportReg, its events are taken from that structured listing (dates with years, venue, checkout link) and no model call is spent on its web page. The page is still read for events linked from it, and is the only source for organizers that are not on MotorsportReg.
- Speed Ventures — direct schedule and details.
- Speed District — direct registration pages.
- SpeedSF — its MotorsportReg listing; the schedule page prints no years and is only a fallback.
- Hooked On Driving — California schedule and linked run-group policies; its other regions arrive through the open listing.
- NASA — the public event finder for the SoCal, NorCal, Arizona, Northwest and Nevada regions; weekends without HPDE are skipped.
- SCCA Track Night in America — SCCA's event finder plus its MotorsportReg checkout links.
- SoCal Drivers Club / SDC — direct schedule and products, including dedicated instructional days.
- Curated official calendars: SCCA San Diego, OnGrid, LightSpeed, Turn8, DriveTrackTime, Open Track Racing, TrackMasters, Golden Gate Lotus, PCA Central Coast/Golden Gate, POC, Audi clubs, and Serge. Turn8, DriveTrackTime, Open Track Racing, TrackMasters and Serge have no MotorsportReg listing, so they still depend on a model reading their page. Some calendars currently yield no accessible upcoming car events; local health warnings identify unconfirmed coverage rather than declaring those calendars empty.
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
