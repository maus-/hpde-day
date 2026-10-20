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

## Published rules and readable briefs update

The approved update removes fixed-origin travel information and subjective beginner/run-off classifications. It introduces independent point-by, passing-area, and published experience-requirement filters. Rules must match one run group, including explicit date restrictions. Old cached beginner fields are discarded without changing event UIDs; rule reports are stored separately and invalidated when source content or extraction schema changes.

The new details view presents a short event brief and group rules. Source links and readable Pacific-time check dates are under **Sources & verification**. Field names, raw timestamps, proposed/held claims, and model check results remain under **Raw extraction (technical)**.

Pre-review verification:

- 108 offline tests pass; Ruff format/lint and mypy pass (35 source files).
- Source distribution and wheel rebuilt and installed in an isolated environment; installed CLI flags and bundled templates rendered outside the checkout.
- Statewide MotorsportReg query verified without an origin/radius (HTTP 200, CA records).
- The user-provided local key successfully called both Responses and Decisions. The key was neither displayed nor copied into tracked files.
- A live HOD event and its linked group-policy page produced an accepted **B – Intermediate: point-by required** claim. Weakly corroborated passing-area/coaching claims were withheld rather than used in filters.
- A normal run obeyed the configured shared **10-call** cap: 7 Responses calls and 3 Decisions calls, with a local reserved estimate of **$0.079807**, not an actual billing statement.
- Current generated schedule: **89 listings**, **2 events with accepted group-rule facts**; the remainder stay unverified or have held claims. Coverage is deliberately bounded and conservative, not complete.
- Offline desktop/360px-mobile checks exercised the new controls, readable briefs, collapsed technical details, and filtered ICS download. No page-level horizontal overflow occurred.

Live checks caught a real semantic extraction error: “you do not need a track-oriented car” had been misclassified as “no prior experience required.” Mandatory meetings had also been classified as prior experience. Decisions rejected these proposals. The final design uses stronger structured extraction, local category guards, and per-field corroboration, so an unsupported requirement does not hide a supported passing rule. Enabled-but-unavailable Decisions leaves claims unverified rather than publishing a fallback assertion.

The earlier first-initialization SQLite race is addressed by serializing repository schema setup. Rule-enrichment caching reuses unchanged content across days; the older raw-discovery caching limitation for date-context/truncated documents remains a follow-up.

### Implementation decisions

- Decisions checks sourced assertions; Responses performs JSON extraction. Model confidence is not a driver-suitability score. Cost: some claims remain unverified and corroboration adds input-token usage.
- All rule filters must match one documented group/date scope. Cost: incompletely documented events may be excluded from narrow rule filters.
- When Decisions is enabled but cannot run, hold new claims while keeping base listings visible. Cost: rule coverage waits for a later run with available budget/API access.
- Keep legacy event identities, but discard old grades and obsolete rule-schema claims. Cost: those cached events need re-enrichment before rule filtering.

### Independent review and fix pass

The independent reviewer found no critical issues. A substantive polarity error in the optional Decisions-off validation path was reproduced and fixed: a quote requiring previous experience can no longer be classified as no prior experience, and suggestions/optional experience cannot become mandatory thresholds. Budget-held checks now retry on the next run, and changing semantic verification settings invalidates the previous policy result. Terminal URLs, fee basis, and source-conflict notices are restored for unverified events.

The final fix pass passed **121 tests**, Ruff formatting/lint, and mypy (35 source files). Every behavior fix had a failing regression test first. Deferred minor items: the technical raw dump retains full held proposals alongside accepted subsets, and a shared missing-key warning uses rules-specific wording. Neither changes published filter results.

Post-fix live verification rechecked one PCA and one HOD event through the production enrichment service with a shared four-call / $0.50 reservation cap. Both Responses and Decisions succeeded: two calls to each endpoint, reserved estimate $0.0252577. Accepted facts include HOD B–Intermediate point-by consent and PCA group sign-off requirements. The generated snapshot retains 89 listings with accepted rule facts for two events; all other rule claims remain unverified or held. The user's `.env` was not modified.

Additional conservative limitation observed: a spelled-out threshold such as “four days” remains visible in the quoted requirement, but the numeric threshold validator currently expects digits, so its numeric filter signal may be withheld. This is a follow-up, not converted into a guessed experience level.

## Useful normalization and schedule cleanup — current verification

This section supersedes earlier implementation limitations where explicitly noted.

- Additive SQLite schema version 3 introduces typed fact/check state, reusable policy versions/bindings, durable extraction/corroboration artifacts, job leases, retry state, and a persistent fairness cursor. The real version-2 database was backed up to the ignored `.cache/pre-facts-v3-backup.sqlite3` before migration. All **93 retained event IDs** remained unchanged; **89 events** are upcoming.
- **162 offline tests pass**, with Ruff formatting/lint and mypy clean (54 source modules at this stage). Tests cover the observed price categories, thresholds written as words, separate group/date conditions, explicit policy binding, staged extraction reuse after budget exhaustion, queue fencing/retry/fairness, readonly status, mobile cards, chips, and calendar parity.
- The live verification invocation obeyed a **ten-call / $2 reservation cap**: ten Responses attempts, estimated reserved $0.0717534, no successful extraction responses. The provider returned BadRequest for the new schema. Local diagnosis identified an arbitrary `offered_groups` mapping, which strict Responses schemas cannot represent. This was replaced with fixed name/quote items and a failing-then-passing SDK strict-schema regression. HTTP 400/permission/model-access failures are blocked rather than repeatedly retried.
- **No further paid attempts were made after reaching that session cap. The corrected new extraction schema is not yet live-verified.** Existing earlier Responses/Decisions success does not establish that this new pipeline has passed live validation. Shared-policy live extraction/reuse also remains unverified; offline boundary tests cover it.
- The three known misleading prices (Turn8 passenger fee $25; ADOPT vehicle value $50,000; Fast In Fast Out discount $75) are withheld from current entry-price display. Pending legacy prices are deliberately not grandfathered as correct. The current local queue is visibly pending, not a claimed completed normalization pass.
- Source distribution and wheel built and installed into an isolated environment; the installed CLI exposes enrichment-only/status/retry modes. Offline dashboard rendering produced 89 desktop rows and 89 mobile cards; its calendar download parsed back to the same 89 event entries.
- Desktop table starts near 513px; at 360px mobile width the first event card starts near **356px**, versus roughly 1,154px before the cleanup. The first registration action is in the initial viewport. No horizontal page overflow occurred.
- Removed the descriptive subheading and eyebrow, repeated generic row-level verification text, duplicate shared passing statements, and canned “See fee details.” Secondary filters collapse on mobile; active chips and a shared selection function drive desktop/cards/calendar.

### Current operational limits

- Queue/model output is deliberately conservative: pending or unavailable work does not become “not stated,” and no private `.env` contents are included in artifacts.
- Migration can reduce displayed prices until validated offers are available. Do not reset the event database to work around pending fields.
- Group policy reuse requires event linkage and offered-group evidence. General policies do not establish seats, registration state, price, or event sound limits.
- The shared call cap can stop between extraction and corroboration; successful extraction remains durable and reused on a later run.
- The corrected live schema and live policy-reuse sample require a later explicitly bounded verification session. This limitation is not concealed behind passing fake-client tests.

### Independent normalization review and final fix pass

No critical issues were reported. The review found and regression-tested fixes for:

- An enrichment detail-page absence overwriting a supported listing-card price: resolution now preserves independently sourced facts outside that check's document set, including during repository reload.
- Speed Ventures accepting the first dollar amount anywhere in a card: extraction now uses only the observed dedicated date/standalone-price column; passenger chips are not entry evidence.
- Losing “Starting at” semantics: published floors retain a **From** prefix.
- Explicit review retries replaying cached held Decisions verdicts: classification cache is bypassed while successful extraction remains reusable.
- Obsolete semantic-version jobs consuming budget: these are superseded before claiming current work.
- Group-check budget pauses blocking a deterministically labeled driver-entry price: the independent supported price publishes while the event remains partly processed.

Final offline evidence: **169 tests pass**, Ruff formatting/lint clean, mypy clean (54 source modules), wheel/sdist rebuilt. An additional field-specific content-change regression proves a changed listing invalidates its price without clearing unrelated sound facts. No additional paid call was made during the fix pass. Corrected-schema live API verification and live shared-policy reuse remain pending. The implementation plan's release-verification step stays incomplete for this reason.

#### Deferred review items

1. Generic policy bindings store a descriptive link locator rather than the exact anchor quote; actual linked-document retrieval remains the underlying binding evidence.
2. Automatic policy season/region/venue and group-alias extraction are not yet populated; production inheritance remains restricted to explicit event links and offered-group evidence.
3. Old same-configuration completed job history is not yet pruned; obsolete semantic-version jobs are now superseded.
4. The diagnostic published-price count omits discovery-only facts, and expanded coverage diagnostics currently render raw JSON.
5. Number-word thresholds without a supported comparator phrase may still be withheld; explicit “at least four” / “minimum four” thresholds work.
6. Generic helper fallback URLs can remain placeholders in rare provenance records; known invalid-price regressions stay unpublished.
7. JS compressed summaries count consent while Python summaries also count passing areas. Both preserve the underlying distinct group/filter/export logic.

#### Execution decisions

- Continued in the clean dedicated `feat/initial-tracker` checkout. Cost: integration/publication remains a later user decision.
- Adjacent helper tasks 2/3 and policy/queue tasks 4/5 share atomic commits while their tests remain separate. Cost: selective task rollback needs a selective patch.
- Fenced stage artifacts retain durable proposals/accepted results; local projections rebuild afterward rather than publishing from network handlers outside the lease transaction. Cost: additional local projection work.
- Per-group corroboration slices persist in content-keyed cache beneath a classification stage, rather than one SQL job per question. Cost: queue diagnostics are stage-level rather than per question.
- Stopped paid verification at ten attempts even though the corrected schema was not yet live-checked. Cost: a later real API run can reveal additional provider-format issues. Earlier API success and offline fake-client tests are not substituted as proof.
- Packaging/migration/render checks omitted from the review were completed separately. Cost: untested operating systems/browser engines and restricted sources can still differ.
