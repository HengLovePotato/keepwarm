---
status: accepted
date: 2026-12-30
---

# Opaque cookie sessions with a CSRF double-submit header

## Context and problem statement

The React app and the API are served from the same origin (nginx proxies `/api`). How should the
browser authenticate, and how do we protect state-changing requests?

## Decision drivers

- Tokens should not be readable by JavaScript (limits the damage of an XSS bug).
- Sessions must be revocable immediately (sign-out, deactivating a teammate).
- Simple for a same-origin SPA; no refresh-token dance.

## Considered options

- JWT access tokens in `localStorage` with a bearer header
- JWT in a cookie
- Opaque random token in an `HttpOnly` cookie, stored hashed in a `sessions` table, with a CSRF
  double-submit header

## Decision outcome

Chosen option: **opaque session tokens in an `HttpOnly`, `SameSite=Lax` cookie**, stored only as
SHA-256 hashes, with sliding expiry. Because cookies are sent automatically, every unsafe request
outside `/public/` must echo a readable `kw_csrf` cookie in an `X-CSRF-Token` header; the API
compares them in constant time. The public lead form is exempt because it acts on no session.

### Consequences

- Good: deactivating a user deletes their sessions and takes effect on the next request.
- Good: a stolen database dump does not contain usable session tokens.
- Good: no token handling in the frontend beyond reading one cookie.
- Bad: one database lookup per request (cheap with the unique index on `token_hash`); expiry
  slides at most every five minutes to avoid a write per request.
- Bad: cross-origin deployments would need `SameSite=None; Secure` and CORS with credentials;
  the bundled nginx avoids this.

### Confirmation

Integration tests check the cookie flags, CSRF rejection (missing and forged), session expiry and
sliding, sign-out, and that a deactivated user's session stops working.
