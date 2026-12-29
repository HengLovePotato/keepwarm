---
status: accepted
date: 2026-12-30
---

# Enforce "one open next step per deal" with a partial unique index

## Context and problem statement

The product's central rule is that an open deal has exactly one dated, assigned next step.
Several paths create next steps: creating a deal, adding one from the deal page, completing the
current one with a follow-up, reopening a closed deal, and web-form enquiries. Two people (or two
browser tabs) can do these at the same moment. How do we make sure a deal never ends up with two
open next steps?

## Decision drivers

- Must hold under concurrency, not only in the happy path.
- "Complete and schedule the next one" must be atomic: never two open, never a moment where the
  completion is saved but the follow-up is lost.
- Should not block deals that legitimately have *no* next step (that is a warning, not an error).

## Considered options

- Application checks only ("is there one already?" before insert)
- A `next_step_id` column on `deals`
- A partial unique index on `tasks (deal_id) WHERE is_next_step AND status = 'open'`, plus row locks

## Decision outcome

Chosen option: **the partial unique index plus a deal row lock**. Services lock the deal row,
check for an existing open next step (for a friendly 409 `next_step_exists`), and insert. The index
is the backstop if anything slips through, and `app.errors` maps the violation to the same 409.
Completing with a follow-up marks the old task done, flushes (freeing the index slot) and inserts
the new task in the same transaction.

A `next_step_id` column was rejected because it duplicates state held in `tasks`, needs updating
on every completion and cancellation, and still does not stop two "open" tasks being flagged as
next steps. "At least one next step" is deliberately *not* enforced: the attention queue flags
deals without one instead.

### Consequences

- Good: impossible to create two open next steps, even with direct SQL.
- Good: winning or losing a deal simply cancels the open next step; reopening requires a new one.
- Bad: lock ordering matters. Every path locks the deal before the task to avoid deadlocks.

### Confirmation

`test_only_one_next_step_survives_eight_simultaneous_creates` fires eight creates at once and
expects one `201` and seven `409`s; `test_double_completion_schedules_one_follow_up` and
`test_database_allows_only_one_open_next_step` cover the other paths.
