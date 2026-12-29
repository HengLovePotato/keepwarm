---
status: accepted
date: 2026-12-30
---

# Assign web leads round-robin under a workspace row lock

## Context and problem statement

Enquiries from the public form should be shared fairly between teammates who opted in. Enquiries
can arrive at the same time (a campaign email, a bot retrying). The same person might also submit
twice. How do we assign leads fairly and avoid duplicate contacts, companies and deals?

## Decision drivers

- Fair: over time each person in the rotation gets the same number of leads.
- Correct under concurrency: two simultaneous leads must not go to the same person because both
  read the same "last assigned" value.
- Find-or-create of contacts and companies must not create duplicates under concurrency.
- Low volume: a small business gets a handful of enquiries a day, not thousands a second.

## Considered options

- Random assignment
- Least-loaded (fewest open deals)
- Round-robin with a cursor on the workspace, under a row lock on the workspace
- Round-robin with a PostgreSQL advisory lock

## Decision outcome

Chosen option: **round-robin with a `lead_cursor` on the workspace row, taken under
`SELECT … FOR UPDATE`**. The lock serialises the whole intake transaction for that workspace:
contact lookup by email, company find-or-create, choosing the next user after the cursor (ids in
order, wrapping), and creating the deal and its "Reply to …" next step. If nobody is in the
rotation, the longest-standing active owner gets the lead.

Random assignment is unfair over small numbers; least-loaded punishes people who keep their deals
open longer and is hard to explain. An advisory lock would work too, but the row lock is simpler
to read, needs no key scheme and naturally covers find-or-create.

### Consequences

- Good: perfectly even distribution under concurrency, and no duplicate contacts or deals from
  double submissions.
- Good: a returning contact with an open deal warms that deal instead of creating another.
- Bad: intake for one workspace is serialised. At small-business volumes this is invisible;
  a high-volume form would need a queue.

### Confirmation

`test_simultaneous_web_leads_are_shared_out_evenly` sends nine enquiries at once to three reps and
expects three each; `test_same_new_email_twice_at_once_makes_one_contact` sends four identical
enquiries at once and expects one contact, one company and one deal.
