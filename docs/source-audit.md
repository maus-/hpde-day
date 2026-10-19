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
