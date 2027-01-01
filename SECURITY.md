# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |

## Reporting a vulnerability

Please **don't open a public issue**. Report privately through GitHub's
[private vulnerability reporting](https://github.com/HengLovePotato/keepwarm/security/advisories/new)
for this repository. Include what you found, how to reproduce it and the impact you expect.

You can expect an acknowledgement within a few days and a plan for a fix once the report is
confirmed. Please give us a reasonable time to release a fix before disclosing it publicly.

## How Keepwarm protects data

- Passwords are hashed with Argon2id. Unknown emails take the same time to reject as wrong
  passwords, and repeated failures lock an account for a few minutes.
- Session and invite tokens are random 256-bit values stored only as SHA-256 hashes. Sessions
  live in an `HttpOnly`, `SameSite=Lax` cookie (`Secure` when `COOKIE_SECURE=true`).
- Every state-changing request outside the public form needs a CSRF double-submit header.
- Workspaces are isolated in every query and by composite foreign keys in the database; records
  from another workspace return 404.
- Roles limit who can change deals, stages, the team and the web form.
- The bundled nginx sends a Content Security Policy and other security headers.

## Deployment checklist

- Serve over HTTPS and set `COOKIE_SECURE=true`.
- Use a strong, unique `POSTGRES_PASSWORD`; never commit `.env` files.
- Set `SEED_DEMO=false` in production (the demo accounts share a published password).
- Keep images and dependencies up to date (Dependabot is configured).
- Back up the database volume and test restores.
