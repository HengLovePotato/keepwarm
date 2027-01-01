# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-30

### Added

- Workspaces with owner, admin and member roles, sign-up, sign-in with lock-out after repeated
  failures, cookie sessions with CSRF protection, and join links for teammates.
- Configurable pipeline stages with win probability and a per-stage "cold after N days" threshold;
  add, rename, reorder and delete.
- Companies and contacts with search, owners, notes and a shared activity timeline.
- Deals with a guarded lifecycle (open, won, lost, reopen), stage history, owner hand-over, and
  a pipeline board with drag and drop or a stage menu.
- One open next step per deal, enforced by the database; completing it can schedule the next in
  the same transaction; reopening a deal requires a new one.
- Needs-attention queue: no next step, next step overdue, going cold and close date passed.
- Tasks for yourself or teammates, grouped into overdue, today and upcoming.
- Duplicate contact suggestions (phone, email, name) and merging.
- Public enquiry form with round-robin assignment, a "Reply to …" next step and honeypot spam
  protection; returning contacts warm their open deal.
- Dashboard, six-month weighted forecast, and performance reports (win rate, average deal, days
  to close, lost reasons, stage funnel, per owner).
- Demo workspace seed, Docker Compose setup, GitHub Actions CI, Dependabot, and documentation
  with ADRs and diagrams.

[Unreleased]: https://github.com/HengLovePotato/keepwarm/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/HengLovePotato/keepwarm/releases/tag/v0.1.0
