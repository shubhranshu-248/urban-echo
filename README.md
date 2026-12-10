# Urban Echo

**A neighbourhood intelligence platform for understanding, prioritising and verifying civic change.**

Residents report what they see: a pothole, a dark streetlight, a blocked drain. Urban Echo does more
than collect complaints. It connects related observations into one issue history without deleting
anyone's contribution, explains why an issue is prioritised, spots problems that keep coming back,
and treats "resolved" as a claim that needs evidence and community confirmation.

> **Student prototype.** Partner and municipal actions in this app are simulated. Urban Echo is not an
> official government channel and does not replace emergency services. The demo neighbourhood
> ("Echo Nagar") is fictional, drawn over a map of Nagpur.

## Live demo

- Web app: https://urban-echo-seven.vercel.app (installable; works offline with the last data seen)
- Developer portal: https://urban-echo-seven.vercel.app/developers
- Interactive API reference: https://urban-echo-ivory.vercel.app/api/docs

**Try the staff side in one click:** open *Sign in* and pick *Moderator*, *Ward office* or
*Field crew* under "Try it as…". These shared demo accounts can only change labelled demo data.
To see community circles, sign up, open *Circles* and join the demo circle (code `ECHODEMO`).

A 3-minute walkthrough is in [`docs/pitch.md`](docs/pitch.md).

## What is in it

| Area | What you can do |
| --- | --- |
| **Explore** | Live map and list with instant filters and search, Ctrl/Cmd+K palette, a guided 10-step tour |
| **Report** | Match-first reporting: see likely duplicates before filing, typed observations (still there, looks fixed, got worse), photo evidence with privacy screening |
| **Issue pages** | Every report kept, explainable severity / confidence / priority, recurrence history, timeline, printable dossier |
| **Lifecycle** | Declarative state machine, fix claims with a 72-hour public challenge window, separate verification, watch period that reopens fixes that do not hold |
| **Residents** | Follow issues, watch up to 5 places, in-app inbox, installable app with offline mode |
| **Community circles** | Private resident associations with invite codes and a *fix-check walk*: claimed fixes nearby, in walking order, with one-tap "looks fixed" / "still there" |
| **Ward office** | Work board with service timers (acknowledge, fix, verify), overdue counts, 30-day on-time performance, crew assignment and bulk steps |
| **Field crew** | Phone-first *My jobs*: nearest first, directions, residents' photos as "before", fix form with the camera |
| **Moderation** | Keyboard-driven queue with reason codes, appeals, held personal information, read-only audit log |
| **Transparency** | Neighbourhood Pulse, per-service scorecards against targets, open data (CSV and GeoJSON, CC BY 4.0), embeddable widget |
| **Platform** | Developer portal, simulated HMAC-signed webhooks with a delivery log, OpenAPI reference |

Everything partner-side (ward office, crews, targets, webhooks) is **simulated** and labelled as
such. The demo neighbourhood's reports are **synthetic** and labelled everywhere they appear.

## Speed

The API runs in Vercel's Singapore region next to the Neon database (about 40 ms of app time for
the issue list). Signed-out reads are cached at Vercel's edge, the map's data is persisted in the
browser between visits, filters run on the client, and pages are prefetched on hover. Every
response carries a `Server-Timing` header, and `.github/workflows/smoke.yml` records production
timings after each deploy.

## Quality

- API: 99 tests (pytest against PostGIS), ruff, mypy, migration drift check.
- Web: Vitest + Testing Library, oxlint, TypeScript, Prettier.
- Accessibility: axe (WCAG 2.1 AA rules) reports no violations on the key pages; every chart
  has a table or text equivalent and status never relies on colour alone.
- End to end: `e2e/demo-path.mjs` walks the demo path against a real API, database and
  production build in CI.

## Stack

| Layer | Technology |
| --- | --- |
| API | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL + PostGIS + pg_trgm |
| Web | React 19, TypeScript, Vite, TanStack Query, React Router, Tailwind CSS, i18next |
| Auth | Email + password (Argon2id), server-side sessions in an httpOnly cookie |
| Hosting | Vercel (web and API), Neon Postgres |

## Run it locally

Prerequisites: Python 3.12+ with [uv](https://docs.astral.sh/uv/), Node 22 with pnpm, and Docker
(or any local Postgres with PostGIS).

```bash
make setup                         # install dependencies
make db                            # start PostGIS on :5432 (docker compose)
cp .env.example apps/api/.env      # adjust if needed
make migrate seed                  # create tables, load categories and the demo area
make api                           # terminal 1: API on http://localhost:8000/api/docs
make web                           # terminal 2: web app on http://localhost:5173
```

To create an admin, set `UE_SEED_ADMIN_EMAIL` and `UE_SEED_ADMIN_PASSWORD` before `make seed`.

`make check` runs lint, type checks and all tests. Backend tests need the `urban_echo_test`
database (created automatically by `make db`).

## Repository layout

```text
apps/api/      FastAPI backend, one folder per domain module (identity, taxonomy, geo, …)
apps/web/      React frontend (features/, api/, i18n/)
e2e/           Browser test of the demo path
docs/adr/      Architecture decision records
infra/         Local database setup
```

Each backend module has `models.py` (tables), `schemas.py` (request and response shapes),
`service.py` (business rules, no HTTP) and `router.py` (thin HTTP layer that checks permissions).

## Principles the code enforces

- A resident's **Report** is separate from the canonical **Issue**; reports are never silently
  merged or deleted.
- Severity is kept separate from evidence confidence.
- "Resolution submitted" is never "verified": a different person must verify it.
- Every privileged action is checked on the server and written to an append-only audit log.
- Reporter identity and exact locations of sensitive categories are never public by default.
- Shared demo accounts can only change synthetic data; webhooks are recorded, never sent.

## Limitations

This is an academic prototype. It has no live municipal integration, makes no citywide coverage
claims, and its matching and priority weights are tunable assumptions to be evaluated, not
validated truths.
