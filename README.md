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

- Web app: https://urban-echo-seven.vercel.app
- API docs: https://urban-echo-ivory.vercel.app/api/docs

## Status

| Milestone | Scope | State |
| --- | --- | --- |
| M1 Foundation | Repo, schema, migrations, auth, roles, categories, areas, CI | Done |
| M2 Observe | Match-first reporting, map, issue pages, photo evidence | Done |
| M3 Connect | Scored matching, typed links, recurrence, explainable priority, synthetic demo | Done |
| M4 Account | Lifecycle state machine, verified fixes with challenge window and watch period, moderation queue and appeals, context notes | Done |
| M5 Understand | Neighbourhood Pulse, dossiers, accessibility, demo | Next |

The full strategy (stack choices, data model, upgrade options, milestones) is in
[`docs/adr`](docs/adr) and the project strategy document.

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

## Limitations

This is an academic prototype. It has no live municipal integration, makes no citywide coverage
claims, and its matching and priority weights are tunable assumptions to be evaluated, not
validated truths.
