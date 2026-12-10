# ADR 0002: Vercel for web and API, Neon for Postgres

Date: 2026-12-10 · Status: accepted

## Decision
Two Vercel projects from this repository: `apps/web` (static Vite build) and `apps/api`
(FastAPI as a Vercel Function via `apps/api/app.py`). The web project rewrites `/api/*` to the API
project, so the browser sees one origin and session cookies stay first-party. Postgres with PostGIS
runs on Neon.

## Consequences
- Serverless instances share nothing in memory, so rate limits live in Postgres.
- Background jobs, when needed, use Vercel Cron or Queues instead of a long-running worker.
- Free tiers are used; prices are rechecked before any paid upgrade.
