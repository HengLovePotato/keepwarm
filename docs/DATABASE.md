# Database

PostgreSQL 16, accessed through SQLAlchemy 2 with psycopg 3. The schema is defined by Alembic
migrations in [`api/migrations/versions`](../api/migrations/versions); the SQLAlchemy models in
[`api/app/models.py`](../api/app/models.py) must match them, which `alembic check` (in CI) and the
`test_models_match_migrations` integration test verify.

## Entity relationship diagram

```mermaid
erDiagram
    WORKSPACES ||--o{ USERS : "has"
    WORKSPACES ||--o{ STAGES : "orders"
    WORKSPACES ||--o{ INVITES : "issues"
    USERS ||--o{ SESSIONS : "signs in with"
    USERS ||--o{ INVITES : "sends"
    WORKSPACES ||--o{ COMPANIES : "keeps"
    COMPANIES |o--o{ CONTACTS : "employs"
    COMPANIES |o--o{ DEALS : "buys through"
    CONTACTS |o--o{ DEALS : "is primary on"
    USERS ||--o{ DEALS : "owns"
    STAGES ||--o{ DEALS : "holds"
    DEALS ||--o{ DEAL_EVENTS : "records"
    DEALS |o--o{ ACTIVITIES : "logs"
    CONTACTS |o--o{ ACTIVITIES : "logs"
    COMPANIES |o--o{ ACTIVITIES : "logs"
    DEALS |o--o{ TASKS : "plans"
    CONTACTS |o--o{ TASKS : "about"
    USERS ||--o{ TASKS : "is assigned"

    WORKSPACES {
        bigint id PK
        text slug UK "public form address"
        text timezone "IANA zone for 'today'"
        char3 currency
        bool form_enabled
        bigint lead_cursor "last user given a lead"
    }
    USERS {
        bigint id PK
        bigint workspace_id FK
        text email UK "unique on lower(email)"
        text role "owner | admin | member"
        bool active
        bool in_lead_rotation
        int failed_logins
        timestamptz locked_until
    }
    SESSIONS {
        bigint id PK
        char64 token_hash UK
        bigint user_id FK
        timestamptz expires_at
    }
    INVITES {
        bigint id PK
        char64 token_hash UK
        text role "admin | member"
        timestamptz expires_at
        timestamptz accepted_at
    }
    STAGES {
        bigint id PK
        text name "unique per workspace, any case"
        int position "unique, deferred"
        int probability "0..100"
        int rot_days "1..365"
    }
    COMPANIES {
        bigint id PK
        text name "unique per workspace, any case"
        text domain "unique when set"
        bigint owner_id FK
    }
    CONTACTS {
        bigint id PK
        bigint company_id FK
        text first_name
        text last_name
        text email "unique per workspace when set"
        text phone
    }
    DEALS {
        bigint id PK
        bigint stage_id FK
        bigint owner_id FK
        text status "open | won | lost"
        bigint value_cents ">= 0"
        date expected_close_date
        text lost_reason "set iff lost"
        timestamptz closed_at "set iff closed"
        timestamptz stage_entered_at
        timestamptz last_activity_at
    }
    DEAL_EVENTS {
        bigint id PK
        bigint deal_id FK
        text kind "created | moved | won | lost | reopened"
        bigint from_stage_id
        bigint to_stage_id
        timestamptz at
    }
    ACTIVITIES {
        bigint id PK
        text kind "call | email | meeting | note | system"
        text body
        timestamptz occurred_at
        bigint deal_id FK "at least one subject"
    }
    TASKS {
        bigint id PK
        text title
        date due_date
        text status "open | done | cancelled"
        bool is_next_step "one open per deal"
        bigint deal_id FK
        bigint assignee_id FK
    }
```

<sub>Source: [`diagrams/erd.mmd`](diagrams/erd.mmd) · rendered: [`diagrams/erd.svg`](diagrams/erd.svg)</sub>

## Tables

| Table | Purpose | Notable columns |
|---|---|---|
| `workspaces` | A business using Keepwarm (the tenant) | `slug` (public form address), `timezone`, `currency`, `form_enabled`, `form_intro`, `lead_cursor` (last user given a web lead) |
| `users` | People in a workspace | `role` (`owner`/`admin`/`member`), `active`, `in_lead_rotation`, `failed_logins`, `locked_until` |
| `sessions` | Signed-in browsers | `token_hash` (SHA-256 of the cookie value), `expires_at`, `last_seen_at` |
| `invites` | Join links | `token_hash`, `role` (`admin`/`member`), `expires_at`, `accepted_at` |
| `stages` | Ordered pipeline stages | `position`, `probability` (0–100 %), `rot_days` (days idle before a deal is stale) |
| `companies` | Organisations | `name`, `domain`, `owner_id` |
| `contacts` | People you sell to | `company_id`, names, `email`, `phone`, `owner_id` |
| `deals` | Opportunities | `stage_id`, `owner_id`, `status`, `value_cents`, `expected_close_date`, `source`, `lost_reason`, `closed_at`, `stage_entered_at`, `last_activity_at` |
| `deal_events` | Append-only history of a deal | `kind` (`created`/`moved`/`won`/`lost`/`reopened`), `from_stage_id`, `to_stage_id`, `at` |
| `activities` | Calls, emails, meetings, notes and system entries | `kind`, `body`, `occurred_at`, `deal_id`/`contact_id`/`company_id` |
| `tasks` | To-dos and next steps | `due_date`, `status` (`open`/`done`/`cancelled`), `is_next_step`, `deal_id`, `assignee_id` |

All ids are `bigint` identity columns. Timestamps are `timestamptz`; calendar values (`due_date`,
`expected_close_date`) are `date`s meaning a day in the workspace's time zone. Money is `bigint`
cents in the workspace currency.

## Constraints that carry business rules

| Constraint | Rule |
|---|---|
| Composite foreign keys `(workspace_id, x_id) → parent(workspace_id, id)` on every child table | A row can only reference rows in its own workspace. Optional references use `ON DELETE SET NULL (x_id)` (PostgreSQL 15+) so only the reference column is cleared. |
| `uq_tasks_open_next_step_per_deal` — unique `(deal_id) WHERE is_next_step AND status = 'open'` | At most one open next step per deal. See [ADR 0002](adr/0002-next-step-invariant-in-the-database.md). |
| `ck_deals_closed_at_matches_status` — `(status = 'open') = (closed_at IS NULL)` | Closed deals have a close time; open ones don't. |
| `ck_deals_lost_reason_matches_status` — `(status = 'lost') = (lost_reason IS NOT NULL)` | Lost deals have a reason; others don't. |
| `ck_deals_value_not_negative`, `ck_deals_status_valid`, `ck_deals_source_valid`, `ck_deals_lost_reason_valid` | Valid values only. |
| `ck_tasks_completed_at_matches_status`, `ck_tasks_next_step_needs_deal` | A closed task has a completion time; a next step belongs to a deal. |
| `ck_activities_has_subject` — `num_nonnulls(deal_id, contact_id, company_id) >= 1` | Every activity is about something. Services remove activities that would lose their last subject before deleting a deal, contact or company. |
| `uq_stages_workspace_id_position` (deferrable, initially deferred) | Stage positions are unique, checked at commit so a reorder can swap positions in one transaction. |
| `uq_stages_workspace_id_name_lower`, `uq_companies_workspace_id_name_lower` | Names are unique per workspace regardless of case. |
| `uq_companies_workspace_id_domain_lower`, `uq_contacts_workspace_id_email_lower` (partial, when not null) | No two companies share a domain and no two contacts share an email, regardless of case. |
| `uq_users_email_lower` | One account per email across all workspaces (sign-in is by email). |
| `ck_stages_probability_range`, `ck_stages_rot_days_range`, `ck_workspaces_slug_format`, `ck_workspaces_currency_format`, length checks | Sane values. |

Friendly API errors for the unique constraints are mapped in
[`app/errors.py`](../api/app/errors.py), so a race that slips past a service check still returns a
clear `409`.

## Indexes

Besides primary keys, unique constraints and the partial unique indexes above:

| Index | Serves |
|---|---|
| `ix_deals_workspace_id_status_stage_id` | The board, attention queue and forecast (open deals by stage) |
| `ix_deals_workspace_id_contact_id`, `ix_deals_workspace_id_company_id` | Deal lists on contact and company pages, open-deal counts |
| `ix_tasks_workspace_id_assignee_id_status` | "My tasks" and the dashboard |
| `ix_tasks_workspace_id_deal_id`, `ix_deal_events_workspace_id_deal_id` | Deal detail |
| `ix_activities_workspace_id_{deal,contact,company}_id` | Timelines |
| `ix_contacts_workspace_id_company_id` | People at a company |
| `ix_<table>_workspace_id` | Tenant scoping on every table |

## Locking

| Operation | Lock |
|---|---|
| Move, win, lose, reopen, edit a deal | The deal row (`FOR UPDATE`) |
| Complete, reopen, edit or delete a task | The deal row first (if any), then the task row |
| Create a next step | The deal row; the partial unique index is the backstop |
| Merge contacts | Both contact rows, in id order |
| Web lead intake | The workspace row, which serialises round-robin assignment and find-or-create |
| Reorder, add or delete stages | All of the workspace's stage rows |
| Sign-in | The user row (failure counter) |

## Migrations

| Revision | File | Change |
|---|---|---|
| `0001` | `20261230_0001_initial_schema.py` | All tables, constraints and indexes above |

Workflow for a schema change:

```bash
cd api
# edit app/models.py, then
uv run alembic revision --autogenerate -m "describe the change"
# review the generated file (autogenerate misses some things, e.g. data migrations)
uv run alembic upgrade head
uv run alembic check          # must report no new operations
uv run pytest tests/integration/test_schema.py
```

The integration suite also runs every migration down to `base` and back up to `head` in a scratch
database to make sure downgrades work.
