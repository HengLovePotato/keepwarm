# API reference

Keepwarm exposes a JSON REST API under `/api/v1`. The machine-readable contract is
[`openapi.yaml`](openapi.yaml), exported from the running app (`python -m app.openapi`); a test
fails if the two drift apart. A live, interactive version is served at `/api/v1/docs`.

## Conventions

| Topic | Rule |
|---|---|
| Base URL | `/api/v1` on the same origin as the web app (nginx or the Vite dev server proxies it) |
| Auth | `POST /auth/login` (or `/auth/register`, `/auth/join`) sets an `HttpOnly` `kw_session` cookie. Send it with every request (`credentials: "same-origin"`). |
| CSRF | Every `POST`, `PATCH`, `PUT` and `DELETE` outside `/public/` must send `X-CSRF-Token` equal to the readable `kw_csrf` cookie. Any response sets that cookie if it is missing, so call `GET /health` first. |
| Money | Integer cents in the workspace currency (`value_cents`, `open_cents`, …) |
| Dates | `date` fields (`due_date`, `expected_close_date`, `today`) are days in the workspace's time zone; `*_at` fields are ISO 8601 instants in UTC |
| Lists | Paginated lists return `{"items": [...], "total": n}` and take `limit` (1–200) and `offset` |
| Partial updates | `PATCH` changes only the fields you send; send `null` to clear an optional field |
| Unknown fields | Rejected with `422` (`extra="forbid"`) |

## Errors

Every error has the same shape:

```json
{
  "error": {
    "code": "next_step_exists",
    "message": "This deal already has an open next step; complete or edit it",
    "details": null
  }
}
```

| Status | When | Example codes |
|---|---|---|
| 401 | No session, expired session, wrong password | `unauthorized`, `bad_credentials` |
| 403 | CSRF check failed or role not allowed | `csrf_failed`, `forbidden` |
| 404 | Not found **or in another workspace** | `not_found` |
| 409 | State conflict or uniqueness | `deal_not_open`, `deal_already_open`, `next_step_exists`, `task_not_open`, `stage_in_use`, `last_stage`, `last_owner`, `email_taken`, `contact_email_taken`, `company_name_taken` |
| 422 | Invalid input or a business rule | `validation_error` (with `details: [{field, message}]`), `value_required`, `reason_required`, `due_date_in_past`, `same_stage`, `activity_in_future`, `reassign_required`, `inactive_user` |
| 423 | Account locked after repeated failures | `locked` |

## Endpoints

### Health and auth

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness and database check |
| `POST` | `/auth/register` | Create a workspace with a default four-stage pipeline and its owner; signs in |
| `POST` | `/auth/login` | Sign in; five wrong passwords lock the account for ten minutes |
| `POST` | `/auth/logout` | End this session |
| `GET` | `/auth/me` | Current user, workspace and the workspace's `today` |
| `GET` | `/auth/invites/{token}` | Preview a join link (email, role, workspace name) |
| `POST` | `/auth/join` | Accept an invite: create the account and sign in |

### Workspace, team and stages

| Method | Path | Who | Description |
|---|---|---|---|
| `GET` | `/workspace` | all | Workspace settings |
| `PATCH` | `/workspace` | admin | Name, time zone, currency, web form on/off and intro |
| `GET` | `/users` | all | Teammates |
| `PATCH` | `/users/{id}` | self / admin / owner | Name and lead rotation (self or admin); role (owner only) |
| `POST` | `/users/{id}/deactivate` | admin | Body `{reassign_to}`: hands over open deals and tasks, ends sessions |
| `POST` | `/users/{id}/reactivate` | admin | Switch a teammate back on |
| `GET` | `/invites` | admin | Pending invites |
| `POST` | `/invites` | admin (owner for admins) | Create a join link; the token is returned once |
| `DELETE` | `/invites/{id}` | admin | Revoke a pending invite |
| `GET` | `/stages` | all | Stages in order, with open and total deal counts |
| `POST` | `/stages` | admin | Add a stage at the end (`name`, `probability`, `rot_days`) |
| `PATCH` | `/stages/{id}` | admin | Rename or retune a stage |
| `PUT` | `/stages/order` | admin | Body `{ids}` listing every stage once |
| `DELETE` | `/stages/{id}` | admin | Only if no deal is in it and it isn't the last stage |

### Companies and contacts

| Method | Path | Who | Description |
|---|---|---|---|
| `GET` | `/companies?q=` | all | Search by name or domain |
| `POST` | `/companies` | all | Create (`name` unique ignoring case; `domain` normalised, e.g. `https://www.x.com/a` → `x.com`) |
| `GET` / `PATCH` | `/companies/{id}` | all | Read with contact and open-deal counts / update |
| `DELETE` | `/companies/{id}` | admin | Contacts and deals stay, without the company |
| `GET` | `/contacts?q=&company_id=` | all | Search by name, email, phone or company |
| `POST` | `/contacts` | all | Create (`email` unique ignoring case) |
| `GET` / `PATCH` | `/contacts/{id}` | all | Read / update |
| `DELETE` | `/contacts/{id}` | admin | Deals stay, without the contact |
| `GET` | `/contacts/duplicates` | all | Likely duplicate pairs with `reasons` (`same_phone`, `same_email`, `same_name`) |
| `POST` | `/contacts/{id}/merge` | admin | Body `{other_id}`: fold the other contact into this one |

### Deals

| Method | Path | Who | Description |
|---|---|---|---|
| `GET` | `/pipeline?owner_id=` | all | Board: open deals per stage with totals and weighted totals |
| `GET` | `/deals/attention?owner_id=&limit=` | all | Open deals with warnings, most urgent first |
| `GET` | `/deals?status=&stage_id=&owner_id=&company_id=&contact_id=&q=` | all | List and search |
| `POST` | `/deals` | all | Create, optionally with `next_step: {title, due_date, assignee_id?}` |
| `GET` | `/deals/{id}` | all | Deal with `attention`, `next_step` and `events` |
| `PATCH` | `/deals/{id}` | owner of the deal / admin | Edit; changing the owner also moves their open next step |
| `POST` | `/deals/{id}/move` | owner / admin | Body `{stage_id}`; open deals only |
| `POST` | `/deals/{id}/win` | owner / admin | Needs `value_cents > 0`; cancels the open next step |
| `POST` | `/deals/{id}/lose` | owner / admin | Body `{reason, note?}`; cancels the open next step |
| `POST` | `/deals/{id}/reopen` | owner / admin | Body `{next_step}`; returns to the stage it left |
| `DELETE` | `/deals/{id}` | admin | Removes the deal, its tasks and history |

`attention.flags` can contain `no_next_step`, `next_step_overdue`, `stale` (idle for more than the
stage's `rot_days`) and `close_date_passed`.

### Activities and tasks

| Method | Path | Who | Description |
|---|---|---|---|
| `GET` | `/activities?deal_id=&contact_id=&company_id=` | all | Timeline, newest first |
| `POST` | `/activities` | all | Log `call`, `email`, `meeting` or `note`; on a deal it moves `last_activity_at` forward |
| `DELETE` | `/activities/{id}` | author / admin | System entries can't be deleted |
| `GET` | `/tasks?scope=mine\|all&status=open\|done\|cancelled\|all&deal_id=&contact_id=` | all | Tasks |
| `POST` | `/tasks` | all | Create; `is_next_step: true` makes it the deal's one open next step |
| `PATCH` | `/tasks/{id}` | assignee / creator / deal owner / admin | Edit an open task |
| `POST` | `/tasks/{id}/complete` | same | Body `{next_step?}`: completes and schedules the next one atomically |
| `POST` | `/tasks/{id}/reopen` | same | Back to open (409 if the deal has another open next step) |
| `DELETE` | `/tasks/{id}` | same | Delete |

### Reports

| Method | Path | Description |
|---|---|---|
| `GET` | `/dashboard` | Your overdue and due-today tasks, the attention queue (yours; everyone's for admins) and this month's numbers |
| `GET` | `/reports/forecast?months=1..12` | Open, weighted and won value per month, slipped and unscheduled deals, per-owner totals |
| `GET` | `/reports/performance?days=7..365` | Win rate, won value, average deal, days to close, lost reasons, stage funnel, per owner |

### Public

| Method | Path | Description |
|---|---|---|
| `GET` | `/public/forms/{slug}` | Workspace name and intro text (404 when the form is off) |
| `POST` | `/public/forms/{slug}/leads` | Body `{name, email, company?, phone?, message?, website?}`; returns `202`. No session or CSRF header. |

## Example session

```bash
BASE=http://localhost:8000/api/v1
JAR=$(mktemp)
curl -s -c "$JAR" "$BASE/health" > /dev/null
CSRF=$(awk '$6 == "kw_csrf" {print $7}' "$JAR")

curl -s -b "$JAR" -c "$JAR" -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"email":"daniel@brightline.example","password":"keepwarm-demo"}' "$BASE/auth/login"

# Create a deal with its first next step
curl -s -b "$JAR" -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"title":"Menu boards","value_cents":420000,
       "next_step":{"title":"Send mock-ups","due_date":"2027-01-04"}}' "$BASE/deals"

# Complete the next step and schedule the one after it
curl -s -b "$JAR" -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"next_step":{"title":"Follow up on mock-ups","due_date":"2027-01-07"}}' \
  "$BASE/tasks/42/complete"
```
