# Verification record — 2026-10-19

## Executed checks

- `uv run ruff format --check .`: passed before independent review.
- `uv run ruff check .`: passed before independent review.
- `uv run mypy src`: passed, 31 source files before independent review.
- `uv run pytest -q`: 71 passing tests before independent review.
- `uv build`: produced source distribution and wheel.
- Installed the wheel into `/tmp/opencode/ca-hpde-wheel-check`, ran its CLI help, and rendered its bundled dashboard template from `/tmp/opencode`, outside the source checkout.
- A normal live collection generated HTML, review JSON, and a round-trip-readable ICS file.
- An offline SoCal/instruction-only run exported 7 calendar entries while retaining all 101 then-current events in the HTML dataset. These are pre-review counts, not completeness guarantees.
- Chromium rendered the real schedule offline at 1440px desktop and 360px mobile. Checked instruction and region filters, screenshots, and mobile document width (360px; table scroll stays contained).
- OpenChamber's browser panel was display-only in this client; automated interaction verification used Playwright instead.

## Live source findings

Speed Ventures, Speed District, and HOD direct schedules parsed successfully. MotorsportReg returned useful listings but detail coverage was partial under the configured budget. SpeedSF and SoCal Drivers Club supplied direct events with some inaccessible/unparsed detail pages. ClubRegistration public discovery redirected to login and remains explicitly unavailable without public event seed URLs.

The initial source pass exposed JSON-LD array variants, date ranges containing two full dates, and Open Track classification loss during detail enrichment. Each was reproduced in a regression test and corrected.

## Verification limits

- No `OPENAI_API_KEY` was present. OpenAI behavior is covered by fake-client boundary tests; no paid/live model extraction has been verified.
- Travel metadata consists of approximate planning estimates. Independent layout safety ratings are not verified and are shown as Unknown.
- Runtime browser fallback is explicitly unsupported; inspected sources use public HTML/JSON.
- Calendar import behavior inside a user's Google account was not exercised. ICS parsing, UID retention, inclusive/exclusive dates, and cancellation fields were tested locally.
- Independent review and resulting final check evidence follow.

## Independent review and final checks

A fresh reviewer inspected all product modules, the plan/spec, tests, and live cached data. The review found cross-source duplicates, overly broad stale flags, and an advanced-only coaching edge case. All were corrected with failing regression tests followed by passing tests. Follow-up checks also corrected loss of known layout during detail enrichment, advanced the offline dashboard's date cutoff in California time, and covered both published SpeedSF seasons.

Final results:

- **83 tests passed**, including offline Chromium interaction, Python/JavaScript filter parity, stale-page date advancement, two-season discovery, image-only PDF preparation, API refusal/malformed responses, ambiguous years, and multi-event field separation.
- Ruff format/check and mypy passed (31 source modules).
- Final wheel and source distribution rebuilt; wheel reinstalled in the isolated verification environment.
- **89 upcoming listings**, **18 with confirmed instruction**, **0 event-level stale flags** immediately after collection. Unknown-layout records are deliberately kept separate when identity cannot be proven.
- **7 entries** in the offline SoCal/instruction-only ICS; complete dataset still embedded in its HTML.
- Generated ICS round-trip parsing succeeded; desktop and 360px mobile browser checks succeeded. Mobile page width remained 360px.
- Zero current extraction-review records; source warnings remain visible. A source with inaccessible calendar assets is still partial even when its known events are fresh.

### Deferred minor findings

1. Concurrent first-ever offline/online event-repository initialization can fail cleanly on a SQLite schema lock. Subsequent runs and normal CLI refresh writers are locked; cache schema initialization is already serialized.
2. LLM extraction keys include the calendar date, and partial/truncated results are not cached. Unchanged documents may incur another budget-bounded call on a later day or when a partial document is retried.

### Decisions made during execution

- Used a new isolated local repository rather than a linked worktree because no original repository existed. It can be relocated if that location is undesirable.
- Used explicit `OpenCode <opencode@localhost>` commit attribution because no user Git identity was configured. Author metadata can be amended later.
- Kept travel figures as clearly labeled planning estimates and unsupported safety ratings Unknown. Route and suitability must be independently confirmed.
- Implemented event-repository migrations with normalization instead of the earlier cache task, keeping schema design beside its first consumer. This concentrated integration work in that task; its tests passed.
- ClubRegistration's public index was unavailable. Implemented real public-event parsing with configurable seed URLs and visible coverage warnings; some PCA/POC events can be missed without seed links.
- Runtime Playwright remains explicitly unsupported until equivalent network controls exist. Current observed sources work via public HTML/JSON; future JavaScript-only schedules may need adapter changes.
- Packaging and browser checks set aside by the reviewer were completed with isolated-wheel rendering and Chromium at desktop/mobile widths. Other operating systems/browser engines were not verified.
- Live OpenAI fidelity remains unverified without a configured key. Boundary tests prove handling, not accuracy of a real model extraction; prompt refinements may still be needed.
- Prior repository, metadata, club discovery, and browser constraints remain as documented; their limitations were not silently relaxed during review.
- Live coverage claims apply only to observed public sources, not exhaustive discovery. Publishers may omit or restrict events.
- This is a new repository with no base branch or remote, so there is no existing integration target. Work remains committed locally on `feat/initial-tracker`; publishing requires a later explicit choice.

## Browser calendar export and organizer-filter update

- Added organizer multi-selection with canonical SpeedSF / SDC aliases and an offline calendar download for the current table selection.
- **85 tests passed**, with Ruff formatting/lint and mypy clean; source distribution and wheel rebuilt.
- The offline browser download is tested byte-for-byte against the CLI serializer for the same events, including Unicode, escaped calendar-like text, stable IDs, and a multi-day event crossing New Year.
- Empty selections disable the download, Reset clears organizer selections, and browser/Python organizer filters agree with the other filter combinations.
- Regenerated `schedule.html` from the retained data without scraping. A real-data offline browser check selected SoCal Drivers Club: **8 visible rows and 8 downloaded calendar entries**, with matching UID sets; Reset restored all 89 listings. Desktop and 360px mobile layouts were checked.
- Organizer choices reflect the current dataset. Existing public-source coverage limitations for PCA/POC are unchanged.
- Independent review found no significant issues and independently reran the 85-test suite, Ruff, and mypy successfully.
