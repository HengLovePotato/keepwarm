# Architecture decision records

Decisions that shaped Keepwarm, written in the [MADR](https://adr.github.io/madr/) format. Each
record states the context, the options considered and why one was chosen. Add a new record
(next number, `NNNN-title-with-dashes.md`) when a decision is hard to reverse or would surprise a
newcomer; supersede rather than edit accepted records.

| # | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-fastapi-sqlalchemy-api-with-react-spa.md) | FastAPI + SQLAlchemy API with a React single-page app | Accepted | 2026-12-30 |
| [0002](0002-next-step-invariant-in-the-database.md) | Enforce "one open next step per deal" with a partial unique index | Accepted | 2026-12-30 |
| [0003](0003-cookie-sessions-with-csrf-double-submit.md) | Opaque cookie sessions with a CSRF double-submit header | Accepted | 2026-12-30 |
| [0004](0004-round-robin-under-a-workspace-lock.md) | Assign web leads round-robin under a workspace row lock | Accepted | 2026-12-30 |
