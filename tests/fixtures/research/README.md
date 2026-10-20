# Research fixtures — event source format audit (2026-10-19)

Compact, source-derived excerpts collected for
`docs/research/2026-10-19-event-source-format-audit.md`. Each file begins with a
comment header giving the source URL, observation date, and how it was obtained
(repo/user cache from 2026-10-19 refresh runs, or a polite live fetch on
2026-10-19 respecting robots.txt). Excerpts are trimmed to the minimum needed to
demonstrate the format; they are not full page captures (full captures live in
`tests/fixtures/live/` and `~/.cache/ca-hpde-tracker/`).

| File | Platform | Demonstrates |
| --- | --- | --- |
| `speedventures-detail-1038.excerpt.html` | speedventures.com (ASP.NET) | labeled `Date:/Price:/Track:/Configuration:` block, single-day |
| `speedventures-detail-1034.excerpt.html` | speedventures.com | same block, two-day event uses `Dates:` label |
| `speeddistrict-bw-2day.event.jsonld.json` | speeddistrict.com (WP + Event Espresso) | schema.org Event JSON-LD with unlabeled Offers |
| `speeddistrict-bw-2day.tickets.txt` | speeddistrict.com | Event Espresso ticket rows labeling day/half-day packages |
| `sdc-chuckwalla-dec4.product.json` | socaldriversclub.com (Squarespace) | Product JSON-LD offer + variants JSON (sale vs list price, stock) |
| `sdc-buttonwillow-pregta.product.json` | socaldriversclub.com | same, non-sale product |
| `msr-www-sv-buttonwillow.event.jsonld.json` | motorsportreg.com | MSR Event JSON-LD: dates/venue/geo/organizer, price-less Offer |
| `msr-hod-laguna-977807.about.txt` | HOD via MSR subdomain | fee only as free text "starting at $574 per day" + discounts |
| `msr-pca-cccr-buttonwillow.rates.txt` | PCA CCCR via MSR | organizer rate table in prose incl. `$395.00.00` typo |
| `msr-turn8-sonoma.about.txt` | Turn8 via MSR | passenger-fee-only trap ($25/$35); run groups/passing detail |
| `msr-lightspeed-laguna.about.txt` | LightSpeed via MSR | "earlybird pricing starting $425" free text |
| `msr-speedsf-blackfriday-bw.about.txt` | SpeedSF via MSR subdomain | "$250 per driver" free text + sound limit |
| `msr-scca-tnia-thunderhill.about.txt` | SCCA TNiA via MSR | stub description, pricing lives off-site |
| `msr-sdc-buttonwillow-1112.about.txt` | SDC via MSR | rich description, no fee (fee on SDC site) |
| `tnia-thunderhill-oct22.pricing.txt` | tracknightinamerica.com | first-party PRICING block ($150 member + $25 weekend membership) |
| `ongrid-buttonwillow-121226.pricing.html` | ongridtrack.com (Squarespace) | tiered pricing HTML table + Event JSON-LD |
| `nasa-drivenasa-5501.excerpt.txt` | members.drivenasa.com | no entry prices in static HTML (relative fee rules only) |
| `clubregistration-event16623.limitation.txt` | clubregistration.net | anonymous event detail access denied ("Event not found") |
