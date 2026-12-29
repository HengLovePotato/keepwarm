## What and why

<!-- What does this change, and what problem does it solve? Link the issue if there is one. -->

## How it was tested

- [ ] `uv run pytest` (api) passes
- [ ] `npm test`, `npm run lint` and `npm run typecheck` (web) pass
- [ ] Added or updated tests for the change
- [ ] Ran it locally and clicked through the affected screens

## Checklist

- [ ] Commit messages follow Conventional Commits
- [ ] New migration added if the models changed (`alembic check` is clean)
- [ ] `docs/openapi.yaml` regenerated if the API changed
- [ ] `CHANGELOG.md` updated under "Unreleased"
