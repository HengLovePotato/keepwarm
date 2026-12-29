# Architecture

This document explains how Keepwarm is put together and why. It follows the
[C4 model](https://c4model.com/) from the outside in, then walks through the key flows.
Diagram sources live in [`diagrams/`](diagrams/) and are rendered to SVG next to them.

## Goals

1. **Make the next step the unit of work.** Every open deal should have exactly one dated,
   assigned next step, and finishing one should naturally lead to the next.
2. **Surface deals going cold before they are lost**, with rules a small team can tune per stage.
3. **Stay correct under concurrent use.** Two people clicking at once must never win a deal twice,
   create two next steps or merge contacts half-way. Correctness is enforced in the database, not
   only in application code.
4. **Be small enough to run on one box** with one command, and easy to read for a new contributor.

Non-goals for 0.1: email sync, calendar integration, custom fields, multiple pipelines.

## C4 level 1: system context

```mermaid
flowchart TB
    rep["<b>Sales team member</b><br/>[Person]<br/>Works deals, logs activity,<br/>completes next steps"]
    admin["<b>Owner / admin</b><br/>[Person]<br/>Sets up the pipeline,<br/>invites the team, merges duplicates"]
    visitor["<b>Website visitor</b><br/>[Person]<br/>Sends an enquiry through<br/>the public form"]
    kw["<b>Keepwarm</b><br/>[Software system]<br/>Lightweight CRM: deals with one next step,<br/>staleness alerts, forecast, round-robin leads"]
    site["<b>Business website</b><br/>[External system]<br/>Links to the public<br/>enquiry form"]

    rep -- "Uses (HTTPS, browser)" --> kw
    admin -- "Configures (HTTPS, browser)" --> kw
    visitor -- "Submits enquiries (HTTPS)" --> kw
    site -. "Links to /f/:slug" .-> kw

    classDef person fill:#c2410c,stroke:#9a3412,color:#ffffff
    classDef system fill:#1c1917,stroke:#000000,color:#ffffff
    classDef external fill:#a8a29e,stroke:#78716c,color:#1c1917
    class rep,admin,visitor person
    class kw system
    class site external
```

<sub>Source: [`diagrams/c4-context.mmd`](diagrams/c4-context.mmd) · rendered: [`diagrams/c4-context.svg`](diagrams/c4-context.svg)</sub>

People use Keepwarm in a browser. Website visitors never sign in: they reach the public enquiry form
at `/f/<workspace-slug>`, usually from a link on the business's own site.

## C4 level 2: containers

```mermaid
flowchart TB
    user["<b>Team member / visitor</b><br/>[Person]"]
    subgraph kw["Keepwarm [Software system]"]
        direction TB
        web["<b>Web app</b><br/>[Container: React 19, TypeScript, Vite,<br/>served by nginx]<br/>Screens for the team and the public form"]
        api["<b>API</b><br/>[Container: Python 3.13, FastAPI,<br/>SQLAlchemy 2, Uvicorn]<br/>REST /api/v1, sessions, business rules"]
        db[("<b>Database</b><br/>[Container: PostgreSQL 16]<br/>Workspaces, people, deals, tasks,<br/>activities; constraints enforce invariants")]
        mig["<b>Migrations & seed</b><br/>[Container: Alembic, CLI]<br/>Schema changes and demo data"]
    end

    user -- "HTTPS" --> web
    web -- "JSON over same-origin /api<br/>(session cookie + CSRF header)" --> api
    api -- "SQL (psycopg 3),<br/>row locks" --> db
    mig -- "DDL / inserts" --> db

    classDef person fill:#c2410c,stroke:#9a3412,color:#ffffff
    classDef container fill:#44403c,stroke:#1c1917,color:#ffffff
    class user person
    class web,api,db,mig container
    style kw fill:#fafaf9,stroke:#78716c,stroke-dasharray: 4 3,color:#1c1917
```

<sub>Source: [`diagrams/c4-container.mmd`](diagrams/c4-container.mmd) · rendered: [`diagrams/c4-container.svg`](diagrams/c4-container.svg)</sub>

| Container | Technology | Responsibility |
|---|---|---|
| Web app | React 19, TypeScript, Vite, TanStack Query, Tailwind; served by nginx | All screens, including the public form. Talks to the API on the same origin. |
| API | FastAPI, Pydantic 2, SQLAlchemy 2, Uvicorn | REST under `/api/v1`, sessions and CSRF, authorisation, business rules, reports. |
| Database | PostgreSQL 16 | Source of truth. Composite tenant keys, CHECK constraints, a partial unique index and a deferred unique constraint enforce invariants. |
| Migrations and seed | Alembic, `python -m app.seed` | Schema changes (run at container start) and demo data. |

## C4 level 3: API components

```mermaid
flowchart TB
    web["Web app"]
    subgraph api["API [FastAPI]"]
        direction TB
        mw["<b>Middleware</b><br/>CORS, CSRF double-submit,<br/>error handlers"]
        deps["<b>Dependencies</b><br/>session lookup, Ctx (user,<br/>workspace, now, today), clock"]
        routers["<b>Routers</b><br/>auth, workspace & team, people,<br/>deals, work, reports, public"]
        services["<b>Services</b><br/>auth, team, stages, people, deals,<br/>tasks, activities, leads, reports, present"]
        domain["<b>Domain rules</b> (pure)<br/>pipeline state machine & attention,<br/>forecast & funnel, duplicates, rotation"]
        models["<b>Models</b><br/>SQLAlchemy 2 mappings"]
    end
    db[("PostgreSQL")]

    web --> mw --> routers
    routers --> deps
    routers --> services
    services --> domain
    services --> models --> db
    deps --> models

    classDef comp fill:#ffffff,stroke:#44403c,color:#1c1917
    class mw,deps,routers,services,domain,models comp
    style api fill:#fafaf9,stroke:#78716c,stroke-dasharray: 4 3,color:#1c1917
```

<sub>Source: [`diagrams/c4-component.mmd`](diagrams/c4-component.mmd) · rendered: [`diagrams/c4-component.svg`](diagrams/c4-component.svg)</sub>

- **Middleware** adds CORS, the CSRF double-submit check for unsafe methods outside `/public`, and
  turns every error into `{"error": {"code", "message", "details"}}`.
- **Dependencies** resolve the session cookie into a `Ctx` (database session, user, workspace,
  `now` from an injectable clock, and `today` in the workspace time zone).
- **Routers** validate input with Pydantic and call one service function each.
- **Services** own transactions. State changes lock the rows they touch (`SELECT … FOR UPDATE`),
  check permissions and rules, write, and commit. `present.py` turns rows into response models,
  loading related names in bulk to avoid N+1 queries.
- **Domain rules** are pure functions with no database: the deal state machine and attention
  flags (`pipeline.py`), forecast, performance and funnel maths (`forecast.py`), duplicate keys
  (`contacts.py`), round-robin assignment (`leads.py`) and calendar helpers (`timeutil.py`).

## Frontend structure

```text
web/src/
├── api/          client.ts (fetch, CSRF header, ApiError), hooks.ts (TanStack Query), types.ts
├── components/   ui primitives, Layout, RequireSession, deal cards and stepper, next-step and task
│                 components, activity composer and timeline, pickers, forms
├── lib/          format.ts (money, relative days against the workspace's today), session context
├── pages/        Dashboard, Pipeline, Deals, DealDetail, Contacts (+ duplicates), Companies,
│                 Tasks, Reports, Settings, Auth (login, register, join), PublicForm
└── routes.tsx    route table; RequireSession loads /auth/me and provides the session
```

- **Server state** lives in TanStack Query. Mutations go through `useAction`, which refreshes all
  cached queries on success: CRM screens overlap so much (a completed task changes the deal, the
  board and the dashboard) that a blanket refresh is simpler and safer than hand-maintained keys.
- **Dates**: the API returns `today` for the workspace, and all "Today", "Overdue" and
  "in 3 days" labels are computed against it, so a rep travelling abroad still sees the team's day.
- **Accessibility**: labelled form controls, cards as labelled regions, keyboard-usable
  comboboxes and dialogs (Escape closes, focus returns), a skip link, and a stage menu on each
  board card as the non-drag alternative to drag and drop.

## Key flows

### Signing in

```mermaid
sequenceDiagram
    autonumber
    actor U as Team member
    participant W as Web app
    participant A as API
    participant D as PostgreSQL

    W->>A: GET /api/v1/auth/me
    A-->>W: 401 + Set-Cookie kw_csrf (readable)
    U->>W: email + password
    W->>A: POST /auth/login (X-CSRF-Token = kw_csrf)
    A->>A: CSRF header matches cookie?
    A->>D: SELECT user FOR UPDATE (lower(email))
    alt locked_until in the future
        A-->>W: 423 locked
    else wrong password
        A->>D: failed_logins + 1 (lock after 5)
        A-->>W: 401 bad_credentials
    else correct
        A->>D: reset failures, INSERT session (sha256(token))
        A-->>W: 200 Me + Set-Cookie kw_session (HttpOnly, SameSite=Lax)
    end
    W->>A: GET /dashboard (cookie)
    A->>D: session by token hash, not expired, user active
    A->>D: slide expiry (at most every 5 min)
    A-->>W: 200 dashboard
```

<sub>Source: [`diagrams/sequence-auth.mmd`](diagrams/sequence-auth.mmd) · rendered: [`diagrams/sequence-auth.svg`](diagrams/sequence-auth.svg)</sub>

### Completing a next step and scheduling the next one

The core flow. The deal row is locked first, then the task, in that order everywhere, so the flow
cannot deadlock with a concurrent win or stage move.

```mermaid
sequenceDiagram
    autonumber
    actor R as Rep
    participant W as Web app
    participant A as API (tasks service)
    participant D as PostgreSQL

    R->>W: "Done…" on the deal's next step
    W->>R: dialog asks for the next one
    R->>W: "Send install schedule", due Sat
    W->>A: POST /tasks/31/complete {next_step}
    A->>D: SELECT deal FOR UPDATE
    A->>D: SELECT task FOR UPDATE
    A->>A: task open? rep allowed? deal open? due not in the past?
    A->>D: UPDATE task SET status = done
    A->>D: UPDATE deal SET last_activity_at = now (warm)
    A->>D: INSERT activity "Done: ..." (system)
    A->>D: flush (frees the one-open-next-step slot)
    A->>D: INSERT new next step (partial unique index guards)
    A->>D: COMMIT
    A-->>W: 200 {task, next_step}
    W->>W: refresh deal, board, dashboard
    Note over A,D: A second click races for the same row lock and gets 409 task_not_open
```

<sub>Source: [`diagrams/sequence-next-step.mmd`](diagrams/sequence-next-step.mmd) · rendered: [`diagrams/sequence-next-step.svg`](diagrams/sequence-next-step.svg)</sub>

### Web enquiry with round-robin assignment

```mermaid
sequenceDiagram
    autonumber
    actor V as Visitor
    participant W as Public form
    participant A as API (leads service)
    participant D as PostgreSQL

    V->>W: name, email, company, message
    W->>A: POST /public/forms/brightline/leads
    alt honeypot filled
        A-->>W: 202 (dropped quietly)
    else real enquiry
        A->>D: SELECT workspace FOR UPDATE (serialises intake)
        A->>D: find contact by lower(email)
        alt contact has an open deal
            A->>D: warm that deal, log the message, add a reply task
        else new or no open deal
            A->>D: find or create company (case-insensitive)
            A->>D: find or create contact
            A->>A: next_assignee(in-rotation users, lead_cursor)
            A->>D: lead_cursor = chosen user
            A->>D: INSERT deal (first stage, source web_form)
            A->>D: INSERT "Reply to ..." next step due today
        end
        A->>D: COMMIT
        A-->>W: 202 received
    end
    W-->>V: "Thanks, we've got your message"
```

<sub>Source: [`diagrams/sequence-web-lead.mmd`](diagrams/sequence-web-lead.mmd) · rendered: [`diagrams/sequence-web-lead.svg`](diagrams/sequence-web-lead.svg)</sub>

### Deal lifecycle

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Open: create (first or chosen stage)<br/>event created
    state Open {
        direction LR
        Lead --> Qualified: move
        Qualified --> Proposal: move
        Proposal --> Negotiation: move
        Negotiation --> Proposal: move back
        Lead --> Proposal: skip ahead
    }
    Open --> Won: win<br/>[value > 0]<br/>next step cancelled
    Open --> Lost: lose<br/>[reason given]<br/>next step cancelled
    Won --> Open: reopen<br/>[new next step]<br/>back in the stage it left
    Lost --> Open: reopen<br/>[new next step]
    note right of Open
        Attention flags while open:
        no next step, next step overdue,
        stale (idle > stage rot_days),
        close date passed
    end note
```

<sub>Source: [`diagrams/state-deal.mmd`](diagrams/state-deal.mmd) · rendered: [`diagrams/state-deal.svg`](diagrams/state-deal.svg)</sub>

### Task lifecycle

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Open: create<br/>[due >= today]
    Open --> Done: complete<br/>(may schedule the next step)
    Open --> Cancelled: deal won or lost<br/>(next steps only)
    Done --> Open: reopen<br/>[no other open next step]
    Cancelled --> Open: reopen<br/>[deal open again]
```

<sub>Source: [`diagrams/state-task.mmd`](diagrams/state-task.mmd) · rendered: [`diagrams/state-task.svg`](diagrams/state-task.svg)</sub>

## Data flow

Level 0 shows Keepwarm as one process exchanging data with the people around it; level 1 breaks it
into the six processes and the data stores they read and write.

```mermaid
flowchart LR
    rep["Sales team member<br/>(owner, admin, member)"]
    admin["Workspace admin"]
    visitor["Website visitor"]
    system(("0<br/>Keepwarm CRM"))

    rep -- "credentials, deals, stage moves,<br/>activities, tasks, next steps" --> system
    system -- "today's tasks, attention queue,<br/>pipeline board, forecast" --> rep
    admin -- "stages, invites, roles,<br/>web form settings, merges" --> system
    system -- "join links, team list,<br/>duplicate suggestions" --> admin
    visitor -- "enquiry (name, email,<br/>company, message)" --> system
    system -- "acknowledgement" --> visitor

    classDef ext fill:#fff7ed,stroke:#c2410c,color:#1c1917
    classDef proc fill:#ffffff,stroke:#1c1917,stroke-width:2px,color:#1c1917
    class rep,admin,visitor ext
    class system proc
```

<sub>Source: [`diagrams/dfd-level0.mmd`](diagrams/dfd-level0.mmd) · rendered: [`diagrams/dfd-level0.svg`](diagrams/dfd-level0.svg)</sub>

```mermaid
flowchart LR
    admin["Admin"]
    rep["Team member"]
    visitor["Website visitor"]

    p1(("1 Authenticate<br/>& manage team"))
    p2(("2 Keep contacts<br/>& companies"))
    p3(("3 Run deals<br/>& next steps"))
    p4(("4 Log activity"))
    p5(("5 Take in<br/>web leads"))
    p6(("6 Report<br/>& forecast"))

    d1[("D1 users, sessions, invites")]
    d2[("D2 contacts, companies")]
    d3[("D3 deals, events, stages")]
    d4[("D4 activities")]
    d5[("D5 tasks")]
    d6[("D6 workspace lead cursor")]

    admin -- "invites, roles, stages" --> p1
    rep -- "credentials" --> p1
    admin -- "merges" --> p2
    rep -- "people, firms" --> p2
    rep -- "move, win, lose, reopen" --> p3
    rep -- "calls, notes" --> p4
    rep <-- "dashboard, forecast" --> p6
    visitor -- "enquiry" --> p5

    p1 <--> d1
    p2 <--> d2
    p3 <--> d3
    p3 <--> d5
    p3 -- "system entries" --> d4
    p4 -- "entries" --> d4
    p4 -- "warm deal" --> d3
    p5 <--> d6
    p5 -- "contact" --> d2
    p5 -- "deal" --> d3
    p5 -- "reply task" --> d5
    p6 <-- "reads" --> d3
    p6 <-- "reads" --> d5

    classDef ext fill:#fff7ed,stroke:#c2410c,color:#1c1917
    classDef store fill:#f5f5f4,stroke:#78716c,color:#1c1917
    class rep,admin,visitor ext
    class d1,d2,d3,d4,d5,d6 store
```

<sub>Source: [`diagrams/dfd-level1.mmd`](diagrams/dfd-level1.mmd) · rendered: [`diagrams/dfd-level1.svg`](diagrams/dfd-level1.svg)</sub>

## Cross-cutting concerns

| Concern | Approach |
|---|---|
| Authentication | Email and password (Argon2id). A random 256-bit session token goes in an `HttpOnly`, `SameSite=Lax` cookie and is stored only as a SHA-256 hash. Sessions slide for `SESSION_DAYS` of idleness. See [ADR 0003](adr/0003-cookie-sessions-with-csrf-double-submit.md). |
| CSRF | Double-submit: a readable `kw_csrf` cookie must be echoed in `X-CSRF-Token` on every POST, PATCH, PUT and DELETE outside `/api/v1/public/`. |
| Brute force | Five wrong passwords lock the account for ten minutes (`423`). Unknown emails take the same time as wrong passwords. |
| Authorisation | Members see the whole workspace but change only their own deals; admins manage stages, invites, deletes and merges; only owners change roles. A workspace always keeps one active owner. |
| Tenancy | Every query filters by the caller's workspace, and composite `(workspace_id, id)` foreign keys make cross-workspace links impossible in the database. Foreign ids from other workspaces return `404`. |
| Concurrency | Row locks around every state change, a partial unique index for one open next step per deal, and a workspace row lock to serialise lead intake. Covered by race tests. See [ADR 0002](adr/0002-next-step-invariant-in-the-database.md) and [ADR 0004](adr/0004-round-robin-under-a-workspace-lock.md). |
| Time | An injectable `Clock` (system or fixed via `FAKE_NOW`). Calendar days are computed in the workspace's IANA time zone. |
| Validation and errors | Pydantic models with `extra="forbid"`; 422 responses list field errors; rule violations carry stable `code`s (`value_required`, `next_step_exists`, …); races that reach a constraint map to friendly 409s. |
| Observability | Structured access logs from Uvicorn, `/api/v1/health` checks the database, container health checks in Docker. |
| API contract | FastAPI generates OpenAPI; `docs/openapi.yaml` is exported from the app and a test fails if it drifts. |

## Deployment

```mermaid
flowchart TB
    %% Put a TLS-terminating proxy in front of port 8080 in production.
    browser["Browser<br/>(desktop or phone)"]
    subgraph host["Docker host (docker compose)"]
        direction TB
        subgraph webc["web container: nginx:1.29-alpine :80"]
            static["Built SPA (dist/)"]
            proxy["/api/ reverse proxy"]
        end
        subgraph apic["api container: python:3.13-slim :8000"]
            entry["entrypoint: alembic upgrade head,<br/>optional demo seed"]
            uvicorn["Uvicorn + FastAPI"]
        end
        subgraph dbc["db container: postgres:16-alpine :5432"]
            pg[("PostgreSQL 16")]
            vol[["volume db-data"]]
        end
    end

    browser -- "GET pages, port 8080" --> static
    browser -- "/api/v1/* calls" --> proxy
    proxy -- "http://api:8000" --> uvicorn
    entry --> pg
    uvicorn -- "postgresql+psycopg://db:5432" --> pg
    pg --- vol

    style host fill:#fafaf9,stroke:#78716c,color:#1c1917
    style webc fill:#fff7ed,stroke:#c2410c,color:#1c1917
    style apic fill:#fff7ed,stroke:#c2410c,color:#1c1917
    style dbc fill:#f5f5f4,stroke:#78716c,color:#1c1917
```

<sub>Source: [`diagrams/deployment.mmd`](diagrams/deployment.mmd) · rendered: [`diagrams/deployment.svg`](diagrams/deployment.svg)</sub>

- `docker compose up --build` starts PostgreSQL, the API and nginx. The API entrypoint runs
  `alembic upgrade head` (and the demo seed if `SEED_DEMO=true`) before Uvicorn starts.
- nginx serves the static build with long-lived caching for hashed assets, sets security headers
  (CSP, `X-Frame-Options`, `nosniff`, referrer policy) and proxies `/api/` to the API container.
- In production, terminate TLS in front of port 8080 and set `COOKIE_SECURE=true`. The API is
  stateless apart from the database, so it can run as several replicas behind the proxy.

## Known limitations

- No email or calendar integration yet: activities are logged by hand.
- One pipeline per workspace and no custom fields.
- Duplicate detection runs in the API over up to 5,000 contacts per request; very large contact
  books would need a database-side approach (trigram indexes).
- Lead-form abuse protection is a honeypot field; there is no rate limiting or CAPTCHA. Put the
  form behind a proxy with rate limits if it gets spam.
- Login lock-out is per account, so a determined attacker can lock a known account for ten
  minutes at a time.
- Reports are computed on request; fine for small teams, but large workspaces would want caching
  or materialised views.
- The Docker images are built in CI; they were not built in the environment where 0.1.0 was made.
