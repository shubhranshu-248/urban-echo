# ADR 0004: Matching engine, priority and synthetic demo data (Milestone 3)

Date: 2026-12-10. Status: accepted.

## Matching (upgrade U5, option A)

Candidates are open, visible issues within `max(150 m, 5 × category radius)` of the pin.
Each gets four signals in [0, 1]:

| Signal | Rule | Weight |
| --- | --- | --- |
| distance | 1 inside the match radius, linear to 0 at 3 radii | 0.45 |
| category | same 1, related pair 0.5, else 0 | 0.25 |
| text | pg_trgm similarity with the issue's public reports, rescaled (0.1 to 0.4 maps to 0 to 1) | 0.20 |
| time | 1 within 14 days of last observation, linear to 0 at the recurrence window | 0.10 |

Without a description the text weight is shared out. Bands: strong at 0.75 or more
**and** the same category; possible at 0.5 or more; weak otherwise. Every suggestion is
stored in `match_candidates` with its signals, band, weights version and decision.

Measured on the synthetic scenario (300 reports, seeds 7, 11 and 23): strong-band
precision 0.88 to 0.90, recall 0.92 to 0.94. Raising the strong threshold to 0.8 or 0.85
cut recall sharply without improving precision, so 0.75 stays. The remaining errors
are mostly different problems of the same kind a few metres apart, which only a
moderator can separate. CI fails if precision or recall drops below 0.85.

## Priority (upgrade U7, option B with C's hints)

`priority = Σ component × weight`, all components 0 to 100: severity 0.30, support
(independent reporters, normalised by active reporters in the area) 0.20, context
(schools, hospitals, bus stops, markets and parks within 150 m) 0.15, recurrence 0.15,
confidence 0.10, age 0.10. A `priority_snapshots` row is written whenever the value or
a component changes, so past explanations can be reconstructed.

## Links and recurrence

`issue_links` holds typed, non-destructive links (duplicate, related, recurrence).
Moderators create duplicate and related links; the system creates a recurrence link when
a new issue appears within 1.5 match radii of a same-category issue that was resolved
inside the category's recurrence window.

## Synthetic demo data (upgrade U20)

`scripts/scenario.py` generates a fictional Echo Nagar with known true links, used both
to evaluate matching and to fill the live demo. Synthetic issues and reports carry a
`synthetic` flag that the UI always shows. Demo accounts are suspended and cannot sign
in. The Vercel build adds the demo once; set `UE_SEED_DEMO=0` to skip, and run
`scripts/scenario.py remove-demo` to delete it.
