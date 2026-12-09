# 0005. API authentication: token scheme

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** PayFlow developer, with the mentor's review

## Context

The PayFlow API needs a way to identify the caller on every request. The decision already taken
(2026-12-06) is **token authentication**. This ADR picks the token scheme.

Forces:

- **Clients are not browsers.** The callers are curl, test clients, load-test scripts and, later,
  other services. Cookies and CSRF add nothing for them.
- **Revocation.** Logout, a password change or deactivating a user must be able to end access
  *now*, not when a credential happens to expire.
- **Read-only database compromise** (a leaked backup or replica, an over-broad pgAdmin session).
  This must not hand an attacker credentials that still work.
- **Minimal technology** (CLAUDE.md §6). A new dependency needs a reason, an exact pin, and
  verified compatibility with Django 6.1.4 and DRF 3.18.3.
- **Cost per request.** Every authenticated request pays for the lookup. A database lookup is
  one indexed query. A stateless check costs only CPU.

## Options considered

### Option A: DRF built-in `rest_framework.authtoken`

Opaque random key, one row per user (`OneToOneField`), sent as `Authorization: Token <key>`.

- Pros: no new dependency, documented, small. Revocation is a row delete.
- Cons: the key is **stored in plaintext**, so a database read gives working credentials. There is
  **no expiry**, so a token lives until it is deleted. There is **one token per user**: logging out
  on one client logs out every client, and two clients share a credential.

### Option B: In-house opaque token, hashed at rest

A random secret (e.g. `secrets.token_urlsafe(32)`) shown to the client once. Only its SHA-256
digest is stored, along with a short non-secret prefix for lookup and display, `user`,
`created_at`, `expires_at` and an optional `last_used_at`. There are several rows per user. A
custom DRF `BaseAuthentication` hashes the presented token and looks up the digest.

- Pros: no dependency. A database read yields no usable credentials. Expiry and per-client
  revocation are built in, and "revoke all" is a single `DELETE … WHERE user_id = ?`. It teaches
  the mechanics. A fast hash is enough because the secret has high entropy; a slow KDF is only
  needed for low-entropy passwords.
- Cons: you own the security-sensitive code (generation, constant-time behaviour, expiry checks,
  cleanup of expired rows). It needs a table and a migration.

### Option C: `django-rest-knox`

A third-party package implementing roughly what Option B describes: hashed tokens, expiry and
several tokens per user.

- Pros: maintained code that you don't write.
- Cons: a new dependency. **Compatibility with Django 6.1 and DRF 3.18 is unverified**: check the
  declared support on PyPI and in its changelog before choosing it. You learn its API rather than
  the mechanism.

### Option D: JWT (`djangorestframework-simplejwt`)

Signed, self-contained access tokens (short-lived) plus refresh tokens.

- Pros: stateless verification with no DB lookup per request. A widely used pattern.
- Cons: a new dependency (**Django 6.1 and DRF 3.18 support unverified**). **An access token can't
  be revoked before it expires** unless you add a denylist, which brings back per-request state.
  Revoking refresh tokens needs the blacklist app (a DB table). Rotating `SECRET_KEY` or the
  signing key invalidates every token. There are more moving parts (two token types, rotation,
  clock skew). For a single API with one database, statelessness buys little.

## Decision

**Option D: JWT with `djangorestframework-simplejwt` 5.5.1** (PyJWT 2.15.1 locked), configured
for **sliding tokens** and kept revocable with a server-side check on every request.

| Aspect | Decision |
|---|---|
| Token type | simplejwt `SlidingToken` subclass (`apps.users.tokens.UserSlidingToken`), HS256 |
| Header | `Authorization: Bearer <token>` |
| Lifetime | `exp` = 24 h after login or the last refresh. `refresh_exp` = 7 days after login, fixed. `POST /auth/refresh` re-signs the same token (same `jti`) with a new `exp`. Past `exp` the token can't be refreshed (PyJWT rejects it first); past `refresh_exp` the client must log in again. |
| Signing key | Its own required env var `DJANGO_JWT_SIGNING_KEY` (fail fast), separate from `SECRET_KEY`, so each can be rotated without the other |
| User claim | `user_id` = `User.public_id` (UUID). The internal bigint id never appears in a token, whose payload anyone holding it can read. |
| Logout | `POST /auth/logout` blacklists the presented token's `jti` (`token_blacklist` app). Other devices stay logged in. The blacklist is checked on every request and every refresh (one `EXISTS` query). |
| Password change | `POST /auth/password` (old + new password). Every token carries `auth_hash` = `user.get_session_auth_hash()` (the HMAC with `SECRET_KEY` that Django uses for sessions). A password change alters it, so every older token fails. The response returns a fresh token. simplejwt's built-in `CHECK_REVOKE_TOKEN` was rejected: it puts an unkeyed MD5 of the password hash in a readable payload. |
| Deactivation | `is_active=False` rejects existing tokens (`CHECK_USER_IS_ACTIVE`, simplejwt default) |
| Other auth | No `SessionAuthentication` on the API, no browsable API: JSON renderer and parser only. The admin keeps its own session login. |
| Defaults | `IsAuthenticated` globally. Only register, login and refresh opt out. |
| Throttling | `ScopedRateThrottle`: `auth_register` 5/min, `auth_login` 10/min per client IP. Counters live in `DatabaseCache`, so the limit is global across gunicorn workers. |
| Duplicate email | 400, `{"email": ["A user with this email already exists."]}`. This reveals that the address is registered, which is accepted while there is no email verification. The throttle limits enumeration. |

## Consequences

- **Compatibility is unverified.** simplejwt 5.5.1 (2025-07) declares Django 4.2–5.2 and Python up
  to 3.13. It does not declare Django 6.1, DRF 3.18 or Python 3.14. Our test suite is the proof.
  Re-check on every simplejwt release.
- Despite JWT, every request hits the database: one user lookup, plus the blacklist check. The
  stateless benefit is given up on purpose in exchange for immediate revocation.
- A leaked token is usable for at most 24 h without a refresh, or 7 days with refreshes, unless
  the user logs out (which kills that token) or changes their password (which kills all of them).
- Rotating `SECRET_KEY` invalidates every token, through `auth_hash`. Rotating
  `DJANGO_JWT_SIGNING_KEY` invalidates every token, through the signature. There is no fallback key
  in either case.
- `OutstandingToken` gets one row per login and `BlacklistedToken` one row per logout. Both grow
  until `manage.py flushexpiredtokens` runs, a periodic job candidate (Celery beat in Phase 2).
- The `DatabaseCache` table is not created by migrations. `manage.py createcachetable` must run in
  every environment (the prod-sim entrypoint, dev setup). Test databases get it automatically.
- Throttling by IP is only meaningful while the API faces clients directly. Behind a proxy, DRF's
  `NUM_PROXIES` must be set or every client shares one bucket.
- Signup does not create a ledger account yet. Challenge 1.4 must add it in the same transaction
  as the user.

## References

- DRF authentication guide (TokenAuthentication, custom authentication):
  https://www.django-rest-framework.org/api-guide/authentication/
- Python `secrets` module: https://docs.python.org/3/library/secrets.html
- OWASP Session Management Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- RFC 6750 (Bearer token usage): https://www.rfc-editor.org/rfc/rfc6750
- simplejwt 5.5.1 source (sliding tokens, blacklist, revoke claim): https://github.com/jazzband/djangorestframework-simplejwt/tree/v5.5.1
- simplejwt on PyPI (declared support): https://pypi.org/project/djangorestframework-simplejwt/
