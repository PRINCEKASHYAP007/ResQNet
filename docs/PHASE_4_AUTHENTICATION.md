# Phase 4 — Authentication & Authorization

Password hashing, registration, login, JWT access tokens, a "current user"
dependency and a reusable role-based authorization dependency.

Out of scope (later phases): any disaster / report / request / team CRUD,
maps, routing, SOS, WebSockets, AI/ML, Redis, PostGIS, refresh tokens,
password reset, rate limiting, and any frontend authentication UI.

## Architecture

```
backend/app/
├── core/security.py      password hashing (Argon2id) + JWT create/verify
├── core/config.py        JWT settings + fail-fast secret validation
├── core/exceptions.py    (Phase 2) now forwards exception headers, e.g. WWW-Authenticate
├── schemas/auth.py       RegisterRequest, LoginRequest, TokenResponse
├── schemas/user.py       UserRead  (whitelisted, safe fields only)
├── services/auth.py      register_user(), authenticate_user()  (no HTTP knowledge)
├── api/deps.py           get_current_user, CurrentUser, require_roles()
├── api/v1/auth.py        the three HTTP endpoints
└── models/user.py        + password_hash column
```

Responsibilities are kept separate: `security.py` is the only module that
touches the hashing/JWT libraries; the service raises domain errors; the router
turns them into HTTP responses; the dependencies protect future endpoints.

## Endpoints

| Method | Path | Auth | Success | Failures |
|---|---|---|---|---|
| POST | `/api/v1/auth/register` | none | **201** `UserRead` | 409 duplicate e-mail, 422 validation |
| POST | `/api/v1/auth/login` | none | **200** `{access_token, token_type, expires_in}` | 401 generic, 422 validation |
| GET | `/api/v1/auth/me` | Bearer | **200** `UserRead` | 401 |

`UserRead` = `id, name, email, role, is_active, created_at`. The API calls the
display name `name`; the database column is `full_name`. Role values are the
enum values (`citizen`, `rescuer`, `coordinator`, `admin`). Errors use the
standard Phase 2 envelope (`{"error": {...}, "request_id": ...}`).

Try it:

```bash
curl -X POST localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' \
  -d '{"name":"Alice","email":"alice@example.com","password":"correct-horse-9"}'
curl -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"correct-horse-9"}'
curl localhost:8000/api/v1/auth/me -H "Authorization: Bearer <access_token>"
```

## Registration flow

1. Validate: `name` 1–200 chars (trimmed, not blank); `email` valid (`EmailStr`);
   `password` 8–128 chars and not whitespace-only (stored exactly as typed).
2. Normalize the e-mail (trim + lower-case) and look for an existing account → 409.
3. Hash the password (Argon2id) and insert a **citizen**.
4. If two requests race past step 2, the unique constraint catches the loser,
   which is reported as the same 409 (only if the e-mail now exists; any other
   integrity error is not disguised).

**No privilege escalation.** `RegisterRequest` has no `role` field, and the role
is set inside the service, not taken from input. Unknown fields (`role`,
`is_active`, `password_hash`, `id`, …) are *ignored*, so `{"role": "admin"}`
still creates a citizen. Higher roles will be granted by administrators in a
later phase.

## Login flow

1. Look up the user by normalized e-mail.
2. Verify the password against `password_hash`, then check `is_active`.
3. Issue an access token.

Every failure — unknown e-mail, wrong password, no password set, inactive
account — returns the **same** `401 "Invalid email or password"`. For an unknown
e-mail (or an account with no hash) a verification against a dummy hash is still
performed, so response time does not reveal which e-mails exist. The login
`email` field is a plain string (not `EmailStr`) so accounts the stricter
registration validator would reject (e.g. a seeded `admin@localhost`) can sign in.

## JWT flow

- Signed with `JWT_SECRET_KEY` using `JWT_ALGORITHM` (HS256 by default; HS384 /
  HS512 supported; nothing else — this also excludes `alg: none`).
- Claims: `sub` (user id, string), `iat`, `exp`. **No role, e-mail or other
  personal data** is embedded.
- Verification checks the signature, the expiry, that `sub` and `exp` exist, and
  pins the accepted algorithm. Malformed, tampered, expired, wrong-secret,
  `alg: none` and algorithm-confusion tokens are all rejected.
- `get_current_user` validates the token first (no database access for bad
  tokens), then performs **one** primary-key lookup. It returns 401 — with a single
  generic message and `WWW-Authenticate: Bearer` — for a missing header (`Not
  authenticated`) or anything invalid (`Could not validate credentials`): bad or
  expired token, deleted user, inactive user, or a nonsensical `sub`.
- Because the token holds no role and the user row is loaded on every request,
  **deactivation and role changes take effect on the very next request.**
  Tokens cannot be revoked individually before they expire (no refresh/blacklist
  in this phase).

## Password hashing

Argon2id via `pwdlib` (random salt per hash, parameters embedded in the hash
string, ~97 chars, stored in `users.password_hash VARCHAR(255)`). A missing,
corrupt or foreign-format stored hash verifies as "wrong password" — it can
never cause a server error. Plain passwords and hashes are never returned by the
API (responses are built from the whitelisted `UserRead`) and never logged.

## Authorization

```python
from app.api.deps import CurrentUser, require_roles
from app.models import User, UserRole

@router.get("/anything")                    # any signed-in user
def anything(user: CurrentUser): ...

@router.post("/events")                     # only these roles
def create(user: User = Depends(require_roles(UserRole.COORDINATOR, UserRole.ADMIN))): ...
```

- **401** = we don't know who you are. **403** = we do, and you may not do this
  (`"You do not have permission to perform this action"`; the required roles are
  not disclosed).
- `require_roles()` with no roles, or a value that isn't a `UserRole`, raises
  `ValueError` at definition time so a typo fails at startup instead of locking
  everyone out. Role strings such as `"admin"` are accepted.
- Roles are the existing `UserRole` enum; nothing was duplicated.

## Environment variables

| Variable | Default | Notes |
|---|---|---|
| `JWT_SECRET_KEY` | public dev default | **Required outside development.** Use ≥32 chars for HS256 (48 for HS384, 64 for HS512). |
| `JWT_ALGORITHM` | `HS256` | `HS256`, `HS384` or `HS512` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | must be > 0 |

Generate a secret: `python -c "import secrets; print(secrets.token_urlsafe(64))"`

When `ENVIRONMENT` is anything other than `development`, the application
**refuses to start** if the secret is a known placeholder (every value ever
shipped in this repo, or anything containing `dev-only-insecure`) or shorter than
the algorithm requires. A test asserts that the default in `docker-compose.yml`
is exactly the refused development placeholder. The error
message never contains the secret; `Settings` holds it as a `SecretStr`.
`docker-compose.yml` passes all three variables through from your shell/`.env`.

## Upgrading an existing database

There are no migrations yet (`Base.metadata.create_all` does not alter existing
tables). A database created in Phase 3 needs the new column once:

```sql
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255);
```

It is idempotent, and existing rows keep working: they get `NULL`, meaning "no
password set", so they simply cannot log in until a password is set. New
databases created from the models already include the column. Without it,
registration fails with a 500 (verified).

Docker: dependencies changed, so rebuild once: `docker compose build backend`
(or `docker compose up --build`).

## Security decisions

- Only a password **hash** is stored; hashing is Argon2id with per-hash salt.
- Generic login errors + dummy-hash verification against user enumeration.
  (Registration necessarily reveals a taken e-mail via 409, as the spec requires.)
- No client control over role, activity or identity at registration.
- Algorithm pinning + required claims defeat `alg: none` and confusion attacks.
- Roles/activity always read from the database, never trusted from the token.
- Secret is masked, never logged, and enforced strong outside development.
- Password length is capped at 128 to bound hashing cost.
- **Not included (yet):** rate limiting / lockout, refresh tokens or revocation,
  e-mail verification, password reset, common-password checks.
- `EmailStr` rejects reserved domains such as `.test`, `.local` and `@localhost`
  at registration.

## Tests

`pytest` from `backend/` (in-memory SQLite by default). Against PostgreSQL:
`TEST_DATABASE_URL=postgresql://…/disaster_test pytest` — the database name must
contain `test` (the tests drop all tables). Auth tests use the same fixtures as
the Phase 3 tests; a `client` fixture points the real app's `get_db` at the
per-test schema, giving each request its own session like production.

| File | Covers |
|---|---|
| `test_auth_core.py` | Argon2 hashing, JWT create/verify (expiry, tampering, `alg: none`, algorithm confusion, missing claims), settings validation, secret masking, `.env.example` |
| `test_auth_register.py` | success, hashed storage, duplicates (incl. case and the race), invalid e-mail/password/name, role-escalation attempts |
| `test_auth_login.py` | success, claims, generic failures, inactive/no-password/corrupt-hash users, dummy-hash timing guard, validation |
| `test_auth_me.py` | valid token, missing/malformed/forged/expired tokens, deleted/inactive users, immediate role/deactivation effect, odd `sub` values |
| `test_auth_authorization.py` | full role × route matrix for `require_roles`, 401 vs 403, DB-sourced roles, factory misuse |
| `test_auth_security.py` | no password/hash/secret in any response, OpenAPI shape, no plaintext anywhere in the DB, nothing sensitive in logs, safe 500 |

One Phase 3 test was adjusted: `test_user_has_no_credential_columns` (which
asserted `password_hash` must not exist) became
`test_user_stores_no_plaintext_credentials`; it allows only `password_hash` and
still forbids `password`, `hashed_password`, `plain_password` and `token`.
