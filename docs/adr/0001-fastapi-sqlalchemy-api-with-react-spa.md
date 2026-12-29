---
status: accepted
date: 2026-12-30
---

# FastAPI + SQLAlchemy API with a React single-page app

## Context and problem statement

Keepwarm needs a JSON API with real business rules, a relational database with strong
constraints, and an interactive UI (a drag-and-drop board, dialogs, live counts). It should be easy
for a small team to run and for contributors to read. Which stack?

## Decision drivers

- Strong PostgreSQL support: composite foreign keys, partial unique indexes, deferred constraints,
  row locks.
- Typed request/response models and a generated OpenAPI contract.
- A UI that feels like an app (optimistic-feeling updates, many small interactions).
- Packages that install reliably from the standard registries in the build environment
  (PyPI and npm were available; Packagist, RubyGems and the Go module proxy were not).

## Considered options

- FastAPI + SQLAlchemy 2 + Alembic, React SPA
- Django + DRF with server-rendered templates and htmx
- Go (chi + pgx), React SPA
- Laravel or Rails

## Decision outcome

Chosen option: **FastAPI + SQLAlchemy 2 + Alembic with a React 19 SPA**, because it gives typed
schemas and OpenAPI for free, SQLAlchemy exposes every PostgreSQL feature the invariants need, and
the board and dialogs are natural in React with TanStack Query. Go, Laravel and Rails were ruled out
in practice because their package registries were not reachable where 0.1.0 was built.

### Consequences

- Good: one source of truth for API types (Pydantic) and a contract test against `openapi.yaml`.
- Good: pure domain functions are testable without a database; services own transactions.
- Bad: two runtimes (Python and Node) to install for development; Docker Compose hides this for
  users.
- Bad: the SPA needs its own auth handling (see [ADR 0003](0003-cookie-sessions-with-csrf-double-submit.md)).

### Confirmation

CI runs Ruff, strict mypy, `alembic check`, the pytest suites, ESLint, `tsc`, Vitest, the
production build and Playwright journeys on every push.
