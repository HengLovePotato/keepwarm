# Contributing to Keepwarm

Thanks for helping. This guide covers setup, the standards the CI enforces and how to propose a
change. By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Set up

Follow [Local development](README.md#local-development) in the README. In short: PostgreSQL 16
with a `keepwarm` role and the `keepwarm` and `keepwarm_test` databases, then `uv sync` in `api/`
and `npm ci` in `web/` (and in `e2e/` if you run the browser tests). `make help` lists shortcuts.

## Before you open a pull request

```bash
# API
cd api
uv run ruff check . && uv run ruff format --check .
uv run mypy .
uv run alembic check
uv run pytest

# Web
cd ../web
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
```

For changes that touch a user journey, also run the Playwright tests (see
[Scripts](README.md#scripts)); they need a freshly seeded database.

## Standards

- **Business rules** go in `api/app/domain` (pure functions, unit tested) or `api/app/services`
  (transactions and locks). Routers stay thin.
- **Every state change locks what it changes.** Lock a deal before its tasks. If a rule can be
  enforced by the database, add the constraint too.
- **Schema changes** need an Alembic migration (`uv run alembic revision --autogenerate -m "…"`),
  reviewed by hand, and `alembic check` must be clean. Update [docs/DATABASE.md](docs/DATABASE.md).
- **API changes** need tests and a regenerated contract: `make openapi` (the drift test fails
  otherwise). Update [docs/API.md](docs/API.md).
- **Frontend**: TypeScript strict, accessible labels for every control, and component tests for
  new behaviour. Dates shown to people use the workspace's `today` from the session.
- **Style** is enforced by Ruff, ESLint and Prettier; don't hand-format.

## Commits and pull requests

Use [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```text
feat(api): add CSV export for contacts
fix(web): keep the board's stage menu in sync after a move
docs: explain lead rotation in the architecture guide
```

Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`. Keep pull
requests focused, fill in the template, and add an entry under **Unreleased** in
[CHANGELOG.md](CHANGELOG.md) for anything user-visible. Significant design choices deserve an
[ADR](docs/adr/README.md).

## Reporting bugs and ideas

Open an issue with the bug or feature template. For security problems, follow
[SECURITY.md](SECURITY.md) instead of opening a public issue.
