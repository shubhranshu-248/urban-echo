# ADR 0001: FastAPI + React on PostgreSQL/PostGIS

Date: 2026-12-10 · Status: accepted

## Decision
A modular-monolith FastAPI backend and a React + TypeScript single-page app, on one PostgreSQL
database with PostGIS and pg_trgm enabled from the first migration.

## Why
- The developer already knows Python, and the defining logic (matching, lifecycle, verification)
  is easiest to test as plain Python services.
- FastAPI publishes an OpenAPI schema; the frontend generates its types from it, so they cannot drift.
- Spatial queries are central to the product, so PostGIS is used from day one rather than retrofitted.

## Alternatives considered
- Django + Django Ninja + GeoDjango: faster admin tooling, more framework magic.
- Supabase: least backend code, but business rules would move into database policies.
