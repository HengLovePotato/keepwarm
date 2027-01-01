<p align="center">
  <img src="docs/logo.svg" width="72" height="72" alt="Keepwarm logo">
</p>

<h1 align="center">Keepwarm</h1>

<p align="center"><strong>A lightweight CRM for small teams that keeps every deal warm.</strong><br>
One next step per deal, stale-deal alerts per stage, a weighted forecast and a web form that shares leads out fairly.</p>

<p align="center">
  <a href="https://github.com/HengLovePotato/keepwarm/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/HengLovePotato/keepwarm/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-c2410c.svg"></a>
  <img alt="Python 3.13" src="https://img.shields.io/badge/python-3.13-3776ab.svg">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.170-009688.svg">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61dafb.svg">
  <img alt="PostgreSQL 16" src="https://img.shields.io/badge/PostgreSQL-16-4169e1.svg">
</p>

![Keepwarm dashboard: today's tasks and the deals that need attention](docs/screenshots/dashboard.png)

## Why

Small sales teams rarely lose deals in one dramatic moment. They lose them quietly: the follow-up
nobody scheduled, the proposal that sat for three weeks, the close date that slipped past without
anyone noticing. Big CRMs can track all of that, but they take a lot of setting up.

Keepwarm is built around one habit: **every open deal has exactly one next step**, with a date and a
person. Completing it asks for the next one. On top of that habit it adds a few rules that catch
deals going cold, a forecast that weights the pipeline by stage, and a public enquiry form that
hands new leads to teammates in turn.

## Features

- **Next steps, enforced gently.** Each open deal can have one open next step (a partial unique
  index guarantees it). Finishing it opens a "what's next?" dialog that completes the old step and
  schedules the new one in a single transaction. Deals without a plan are flagged, never blocked.
- **Needs-attention queue.** Open deals are flagged for *no next step*, *next step overdue*,
  *going cold* (no activity for longer than the stage allows, set per stage) and *close date
  passed*, then sorted most urgent first, with the biggest deals ahead on ties.
- **Pipeline board.** Stages with counts, totals and weighted totals; drag a card or use its stage
  menu. Configurable stages with win probability and a "cold after N days" threshold.
- **Deal lifecycle.** `open → won | lost → reopen`, guarded by row locks: wins need a value, losses
  need a reason, reopening needs a new next step and returns to the stage the deal left. Every move
  is recorded for the funnel and cycle-time reports.
- **Contacts and companies** with a timeline of calls, emails, meetings and notes. Logging a touch
  on a deal resets its staleness clock and also files the entry under its contact and company.
- **Duplicate finder and merge.** Suggests pairs with the same phone (normalised), the same email
  (ignoring case, `+tags` and Gmail dots) or the same full name at the same company. Merging moves
  deals, activities and tasks, fills the survivor's blanks and combines notes.
- **Web enquiry form** at `/f/<workspace>`. Creates the contact, company and a deal with a
  "Reply to …" next step due today, assigned round-robin to teammates who opted in. A returning
  contact's open deal is warmed up instead of duplicated. Includes a honeypot field.
- **Reports.** Six-month forecast (open, weighted and won per month, with slipped and unscheduled
  deals called out), win rate, average deal, days to close, lost reasons, stage funnel and a
  per-owner table.
- **Teams.** Owner, admin and member roles; join links that are shown once and stored hashed;
  deactivating someone hands their open deals and tasks to a colleague and signs them out.
- **Time zones done properly.** "Today", "overdue" and month boundaries follow the workspace's
  time zone, not the server's or the browser's.

| | |
|---|---|
| ![Pipeline board](docs/screenshots/pipeline.png) | ![Completing a next step asks for the next one](docs/screenshots/next-step.png) |
| ![Reports: forecast and performance](docs/screenshots/reports.png) | ![Duplicate contacts with merge buttons](docs/screenshots/duplicates.png) |
| ![Public enquiry form](docs/screenshots/web-form.png) | <img src="docs/screenshots/mobile-dashboard.png" alt="Dashboard on a phone" width="260"> <img src="docs/screenshots/mobile-deal.png" alt="Deal page on a phone" width="260"> |

## Tech stack

| Layer | Choice |
|---|---|
| API | Python 3.13, FastAPI 0.170, Pydantic 2, Uvicorn |
| Data | PostgreSQL 16, SQLAlchemy 2.1 (psycopg 3), Alembic migrations |
| Auth | Opaque session tokens in an HttpOnly cookie (SHA-256 at rest), CSRF double-submit header, Argon2id passwords, login lock-out |
| Web | React 19, TypeScript 6, Vite 8, React Router 8, TanStack Query 5, Tailwind CSS 4 |
| Tests | pytest (unit + integration on real PostgreSQL), Vitest + Testing Library, Playwright |
| Tooling | uv, Ruff, mypy (strict), ESLint, Prettier, GitHub Actions, Dependabot |
| Runtime | Docker Compose: `postgres:16-alpine`, `python:3.13-slim`, `nginx:1.29-alpine` |

## Architecture

The browser talks only to the web container. nginx serves the built single-page app and proxies
`/api` to the FastAPI service on the same origin, so the session cookie stays first-party. Routers
stay thin: services hold the business rules and lock rows; the pure rules (lifecycle, attention,
forecast, duplicates, rotation) live in `app/domain` and are unit tested without a database.
PostgreSQL constraints back up every invariant that matters.

```mermaid
flowchart LR
    user["Team member / visitor"] -- HTTPS --> web["Web app<br/>React + nginx"]
    web -- "same-origin /api<br/>cookie + CSRF header" --> api["API<br/>FastAPI services"]
    api -- "SQL, row locks" --> db[("PostgreSQL 16<br/>constraints, partial unique index")]
```

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (C4 context, containers and components, key
flows, deployment), [docs/DATABASE.md](docs/DATABASE.md) and [docs/API.md](docs/API.md).

## Quick start

### With Docker (one command)

```bash
cp .env.example .env        # optional: the defaults work
docker compose up --build
```

Open <http://localhost:8080>. The API container applies migrations and, with `SEED_DEMO=true`
(the default), loads the demo workspace on first start.

### Local development

You need Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 22 and PostgreSQL 16.

```bash
# 1. Database
psql -U postgres -c "CREATE ROLE keepwarm LOGIN PASSWORD 'keepwarm' CREATEDB"
psql -U postgres -c "CREATE DATABASE keepwarm OWNER keepwarm"
psql -U postgres -c "CREATE DATABASE keepwarm_test OWNER keepwarm"

# 2. API on :8000
cd api
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run python -m app.seed --reset
uv run uvicorn app.main:app --reload --port 8000

# 3. Web app on :5173 (in another terminal; proxies /api to :8000)
cd web
npm ci
VITE_DEMO_HINT=true npm run dev
```

Open <http://localhost:5173>. Interactive API docs are at <http://localhost:8000/api/v1/docs>.

### Demo accounts

The demo is **Brightline Signs & Print**, a signage shop in Kuala Lumpur (MYR, `Asia/Kuala_Lumpur`).
Every account uses the password `keepwarm-demo`.

| Email | Role | Notes |
|---|---|---|
| `aisha@brightline.example` | Owner | Not in the lead rotation |
| `daniel@brightline.example` | Admin | Next in line for a web lead |
| `mei@brightline.example` | Member | |
| `raj@brightline.example` | Member | Got the last web lead |

Dates in the demo are relative to "now", so there is always something overdue, something due today
and a few deals going cold. To reproduce the screenshots exactly, seed with
`--now 2026-12-30T09:00:00+08:00` and start the API with `FAKE_NOW` set to the same value.

## Configuration

API settings come from environment variables (or `api/.env`). See [`api/.env.example`](api/.env.example)
and [`.env.example`](.env.example) for Docker Compose.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://keepwarm:keepwarm@localhost:5432/keepwarm` | SQLAlchemy URL for the API, Alembic and the seed |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Origins allowed to call the API with cookies (not needed behind the bundled nginx) |
| `COOKIE_SECURE` | `false` | Mark session and CSRF cookies `Secure`; set `true` behind HTTPS |
| `SESSION_DAYS` | `14` | Idle days before a session ends (sliding) |
| `LOGIN_MAX_FAILURES` | `5` | Wrong passwords in a row before the account locks |
| `LOGIN_LOCK_MINUTES` | `10` | How long a lock lasts |
| `INVITE_DAYS` | `7` | How long a join link works |
| `FAKE_NOW` | unset | Freeze the clock (ISO 8601 with offset) for demos and e2e tests |
| `LOG_LEVEL` | `INFO` | Python log level |
| `TEST_DATABASE_URL` | `…/keepwarm_test` | Database the integration tests drop and recreate (shell environment) |
| `SEED_DEMO` | `true` (compose) | Load the demo workspace when the API container starts |
| `KEEPWARM_API_URL` | `http://127.0.0.1:8000` | Where the Vite dev and preview servers proxy `/api` |
| `VITE_DEMO_HINT` | unset | Show the demo accounts on the sign-in page (build time) |

## Scripts

| Where | Command | What it does |
|---|---|---|
| root | `make help` | List the Makefile shortcuts (`up`, `install`, `test`, `lint`, `openapi`, …) |
| `api/` | `uv run uvicorn app.main:app --reload` | Run the API |
| `api/` | `uv run alembic upgrade head` / `uv run alembic check` | Migrate / check models match migrations |
| `api/` | `uv run python -m app.seed --reset [--now ISO]` | Reload the demo workspace |
| `api/` | `uv run pytest` | Unit and integration tests (needs PostgreSQL) |
| `api/` | `uv run ruff check . && uv run ruff format --check . && uv run mypy .` | Lint, format check, strict types |
| `api/` | `uv run python -m app.openapi > ../docs/openapi.yaml` | Regenerate the OpenAPI document |
| `web/` | `npm run dev` / `npm run build` / `npm run preview` | Dev server, production build, preview the build |
| `web/` | `npm test` / `npm run lint` / `npm run typecheck` / `npm run format:check` | Vitest, ESLint, `tsc`, Prettier |
| `e2e/` | `npx playwright test` | Browser journeys (API on :8000 with `FAKE_NOW`, `npm run preview` on :4173, freshly seeded) |
| `e2e/` | `SCREENSHOTS=1 npx playwright test --grep @screenshots --project=desktop` | Regenerate `docs/screenshots` |

## Project structure

```text
keepwarm/
├── api/                      FastAPI service
│   ├── app/
│   │   ├── domain/           pure rules: pipeline, forecast, contacts, leads, time
│   │   ├── services/         business logic with row locks (deals, tasks, people, leads, …)
│   │   ├── routers/          thin HTTP layer under /api/v1
│   │   ├── models.py         SQLAlchemy models
│   │   ├── schemas.py        Pydantic request/response models
│   │   ├── main.py           app factory, CSRF middleware, error handlers
│   │   ├── seed.py           demo data
│   │   └── openapi.py        exports docs/openapi.yaml
│   ├── migrations/           Alembic (one reviewed initial migration)
│   ├── tests/{unit,integration}/
│   ├── Dockerfile · docker-entrypoint.sh · pyproject.toml · uv.lock
├── web/                      React single-page app
│   ├── src/{api,components,lib,pages,test}/
│   ├── Dockerfile · nginx.conf · vite.config.ts
├── e2e/                      Playwright journeys and screenshot spec
├── docs/                     architecture, database, API, ADRs, diagrams, screenshots
├── .github/                  CI workflow, Dependabot, issue and PR templates
├── docker-compose.yml · Makefile · .env.example
└── CHANGELOG.md · CONTRIBUTING.md · SECURITY.md · CODE_OF_CONDUCT.md · PUSHING.md · LICENSE
```

## Testing

| Suite | Count | What it covers |
|---|---|---|
| API unit (`api/tests/unit`) | 69 | Lifecycle rules, attention flags and ordering, weighted rounding, forecast buckets, funnel, duplicate keys, round-robin fairness, time zones, hashing |
| API integration (`api/tests/integration`) | 94 | The API against PostgreSQL with a movable clock: auth and lock-out, CSRF, sessions, invites, roles and tenancy, deals, tasks, activities, people and merges, web leads, reports, stages; races (8 simultaneous wins, 8 next-step creates, double completion, crossed merges, 9 parallel web leads); DB constraints; migration round trip; model and OpenAPI drift |
| Web (`web/src/**/*.test.ts(x)`) | 38 | Formatting, the API client, deal and task components, the contact picker and the main pages with a mocked API |
| End-to-end (`e2e/`) | 5 | Four desktop journeys and a phone check in Chrome, each asserting no console errors |

```bash
cd api && uv run pytest          # needs PostgreSQL; drops and recreates keepwarm_test
cd web && npm test
```

All suites above passed locally, and a fresh `git clone` was checked with lint, type checks, tests
and the production build. The Docker images could not be built in the environment this was made
in (no access to Docker Hub); the CI workflow builds both images on every push.

## Deployment

Any host that runs Docker Compose works: put a TLS-terminating proxy (Caddy, Traefik, a cloud load
balancer) in front of port 8080, set `COOKIE_SECURE=true`, choose a strong `POSTGRES_PASSWORD`, and
set `SEED_DEMO=false`. Migrations run automatically when the API container starts. Back up the
`db-data` volume (or point `DATABASE_URL` at a managed PostgreSQL 16). Details and a diagram are in
[docs/ARCHITECTURE.md#deployment](docs/ARCHITECTURE.md#deployment).

## Roadmap

- Email in and out: log sent mail automatically and send next-step reminders.
- Calendar sync for meetings and due dates.
- CSV import and export for contacts, companies and deals.
- Custom fields and multiple pipelines.
- Per-rep quotas next to the forecast.
- An audit log view and fine-grained permissions.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, coding standards and
the Conventional Commits format, and follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report
security issues privately as described in [SECURITY.md](SECURITY.md). Publishing notes for this
repository are in [PUSHING.md](PUSHING.md).

## License

[MIT](LICENSE)
