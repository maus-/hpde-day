# Public source audit

Inspection date: 2026-10-19. Successful inspection is not a completeness guarantee.

## OpenAI

Official `https://platform.openai.com/docs/models/gpt-4.1-mini` confirms image input, Responses API, and structured outputs. Default `gpt-4.1-mini`; input/output prices $0.40/$1.60 per million tokens. Budget accounting reserves an upper-bound local estimate, not an invoice or provider billing cap. Cached input discounts are not assumed. Model and rates are configurable.

## Source observations

- Speed Ventures public `/events/Default.aspx` contains track cards, explicit date ranges, prices, and novice notes. A December 6 (Sunday) card says Saturday coaching: preserve as a conflict, not confirmed instruction.
- MotorsportReg `/calendar/` is a client-rendered search shell. Public search parameters and backing data require inspection before implementation.
- ClubRegistration home is a login screen, not a public schedule. Public event access must be verified separately; home-page merchandise is not an event.
- Speed District links `/2026-schedule/` and `/eventz/…` registration pages.
- SpeedSF links `/events2026` and public MotorsportReg event pages; homepage includes explicit event-date alt text. Slip Happens is a paddock cone course and outside this track-day scope.
- HOD links `/track-days-schedule/california/` and public MSR events; homepage promotional cards often omit years.
- SoCal Drivers Club official identity verified at `https://www.socaldriversclub.com/` and `/events`. Listings link `/event-registration/p/…`; some open days explicitly require experienced drivers, while Beginner Days include classroom coaching.

## Verified extraction structures

- MSR's public calendar JavaScript `BRzdx3Y3.js` advertises `/api/calendar/events/`. The `types` parameter takes **slugs**, not UUIDs. The current statewide query uses `types=hpde-driver-school,open-track-day`, `country=US`, `region=CA`, `page`, and `pageSize`, with no origin coordinates or radius. An October 19 probe returned HTTP 200 and 85 California records. Local type/venue validation remains mandatory. Public details provide schema.org Event JSON-LD.
- Speed Ventures: `a.absolutelink` parent cards with `h4` and nowrap date spans.
- Speed District: `.sd-event-card` registration cards on `/events/`; annual table is supported as a parser fallback.
- SpeedSF: `.ssf-card` with dated `.ssf-card-date`, venue heading, HPDE event components, and MSR registration links. Explicit year is in the document title; discover the current schedule URL from the homepage.
- HOD California: `.hod-event` cards with dates plus an authoritative `data-end-date` year. Mixed Thunderhill 3/5-mile days require a detail check.
- SDC: dated headings segment `.sqs-html-content`; products expose `h1.product-title`, `.product-description`, and Product AggregateOffer JSON-LD.
- ClubRegistration: no public searchable index was located. Home redirects to login; known public signUp links can expose event tables but past/deleted events return “Event not found.” Configure `CA_HPDE_CLUB_URLS` with public links for the requested PCA/POC chapters. This is a documented discovery limitation, not complete club coverage.

Raw public-response fixtures are saved with retrieval URL/time metadata under `tests/fixtures/live`. Test-only synthetic club data is explicitly inline in its unit test and is never loaded by runtime code.

## Rules enrichment and Decisions

Official Decisions guide: https://developers.openai.com/api/docs/guides/decisions (checked 2026-10-19). Public beta, `POST /v1/decisions`, `gpt-6-luna`, Python SDK >=3.26.0. Supports independent typed questions on shared text/image evidence. Decisions pricing is $0.10 per million input tokens with no output/cache charge; Responses pricing is separate.

Official Luna model reference: https://developers.openai.com/api/docs/models/gpt-6-luna. Supports Responses structured outputs and image input. Used with low reasoning effort for quoted group-rule extraction. The project uses the shared per-run budget for both endpoints.

Live verification exposed a semantic extraction error: a vehicle requirement was categorized as no prior experience, and mandatory meetings as prior experience. Decisions rejected these claims. The implementation now checks individual fields independently and preserves rejected proposals only in collapsed technical evidence; valid passing facts can survive an unrelated rejected requirement.

## West Coast widening and structured listings (2026-12-27)

- The MSR calendar API accepts one `region` per request; the five covered states are read separately (CA 111 records, WA 108, OR 9, AZ 7, NV 3 on this date). `vchRegion` is organizer-typed text ("ca ", "NEVADA"), normalized before filtering. A venue must be in the catalogue and in the state the row names.
- Washington is dominated by two organizers at Pacific Raceways and The Ridge. Competition-licensing schools there are typed "Open Track" and are screened out by title.
- Speed District cards now link `/events/<slug>/`, not `/eventz/`; the card's title link is used whichever path it has.
- SpeedSF's schedule moved to `/events`, titled "2026 & 2027", with cards dated "Jun 6–7" under month headings and no year. Its MSR listing ("Speedsf.com") carries full dates and is used instead.
- `tracknightinamerica.com/events` redirects to `scca.com/events/?program_type=track-night-in-america`. Each listed event carries a `data-lgaf-pin` JSON attribute with title, link and ISO date. SCCA's robots file sets a 10-second crawl delay, which the fetcher honors. Event pages carry no checkout link in static HTML; the MSR listing ("SCCA - National - Track Night in America") supplies it.
- NASA's finder at `members.drivenasa.com/events?region_id=N` lists a region's events as `.event-card` blocks with title link, "#id: date range, year", "At <venue>" and "Event Type(s)". Region ids: SoCal 1, NorCal 2, Arizona 3, Northwest 53, Nevada 54. The unfiltered finder pages three regions at a time. Each region ends with an empty placeholder card.
- Hooked On Driving's Pacific Northwest and Arizona/Southwest pages listed no events on this date; its national table prints dates without years.
- Organizers with an MSR listing on this date: SpeedSF, LightSpeed, Golden Gate Lotus, OnGrid, Audi Club Golden Gate and Southern California, SCCA San Diego, Track Night. None found for Turn8, DriveTrackTime, Open Track Racing, TrackMasters, Serge, PCA Central Coast/Golden Gate or POC.
