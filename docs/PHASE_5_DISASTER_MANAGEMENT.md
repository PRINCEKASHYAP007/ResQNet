# Phase 5 — Disaster Management

REST APIs for disaster events, hazard reports and safe locations, built on
the Phase 3 models and the Phase 4 authentication/authorization system. No
maps, routing, SOS, WebSockets, AI/ML or external APIs are involved.

## 1. Objective

Let authenticated users, according to role, create, view and update disaster
events, submit and triage hazard reports, and manage safe locations — the
backend foundation Phases 6–11 will build on.

## 2. New endpoints

| Method | Path | Roles | Notes |
|---|---|---|---|
| POST | `/api/v1/disasters` | coordinator, admin | 201 |
| GET | `/api/v1/disasters` | any authenticated | filters: `hazard_type`, `severity`, `status`, `limit`, `offset` |
| GET | `/api/v1/disasters/{id}` | any authenticated | 404 if missing |
| PATCH | `/api/v1/disasters/{id}` | coordinator, admin | partial update; also how a disaster is resolved |
| POST | `/api/v1/hazards` | any authenticated | 201; verifies `disaster_id` exists (404) |
| GET | `/api/v1/hazards` | any authenticated | filters: `disaster_id`, `hazard_type`, `severity`, `status`, `limit`, `offset` |
| GET | `/api/v1/hazards/{id}` | any authenticated | 404 if missing |
| PATCH | `/api/v1/hazards/{id}` | rescuer, coordinator, admin | status only |
| POST | `/api/v1/safe-locations` | coordinator, admin | 201; verifies `disaster_id` exists if given (404) |
| GET | `/api/v1/safe-locations` | any authenticated | filters: `disaster_id`, `type`, `status`, `is_active`, `limit`, `offset` |
| GET | `/api/v1/safe-locations/{id}` | any authenticated | 404 if missing |
| PATCH | `/api/v1/safe-locations/{id}` | coordinator, admin | partial update |

No DELETE endpoints exist for any of the three resources, matching the
brief: lifecycle is managed through `status`, not destruction. All three
routers are included from `app/api/v1/router.py`; the existing
`/api/v1/auth/*`, `/api/v1/test`, `/health` and `/ready` endpoints are
unchanged (see the regression tests). All twelve endpoints require a bearer
token and appear at `/docs` with summaries, request/response schemas and
status codes, generated automatically by FastAPI/OpenAPI — no custom docs UI.

## 3. Authorization

Enforced with the existing `require_roles()` / `CurrentUser` dependencies
from Phase 4 (`app/api/deps.py`); nothing new was added to that system.

| | view disasters/hazards/safe-locations | create/update disaster | submit hazard report | change hazard status | create/update safe location |
|---|---|---|---|---|---|
| **citizen** | ✅ | ❌ | ✅ | ❌ | ❌ |
| **rescuer** | ✅ | ❌ | ✅ | ✅ | ❌ |
| **coordinator** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **admin** | ✅ | ✅ | ✅ | ✅ | ✅ |

401 means "we don't know who you are" (missing/invalid/expired token); 403
means "we know who you are, and this role can't do that" — both are the
existing Phase 4 behaviour, unchanged.

## 4. Disaster lifecycle

`EventStatus`: `monitoring → active → contained → resolved` (existing Phase
3 enum; not renamed). There is no destructive delete. Resolving a disaster is
just an update:

```
PATCH /api/v1/disasters/{id}
{"status": "resolved"}
```

If `ended_at` isn't given explicitly, the service stamps it with the current
time the moment status becomes `resolved`; moving *away* from `resolved`
does not clear it. An explicit `ended_at` in the same request is respected
as-is (still checked by the model's own `ended_at >= started_at` constraint).

## 5. Hazard reporting workflow

Any authenticated role may submit a report (`POST /api/v1/hazards`);
`reported_by` always comes from the token, never the request body, and the
referenced `disaster_id` must already exist (404 otherwise). New reports
start `pending` (`ReportStatus`, existing Phase 3 enum: `pending → verified
/ rejected / resolved`). Moving a report between these statuses
(`PATCH /api/v1/hazards/{id}`, `{"status": "..."}`) is restricted to
rescuer/coordinator/admin — citizens can report hazards but not triage them.
The PATCH endpoint only accepts `status`; correcting a report's own content
(title, severity, location) is not exposed in this phase.

## 6. Safe-location workflow

Coordinator/admin create and update safe locations. `SafeLocationType`
(`shelter`, `hospital`, `evacuation_point`, `supply_depot` — the existing
Phase 3 enum) and `SafeLocationStatus` (`open`, `full`, `closed`) are
unchanged. `disaster_id` is optional (a hospital can exist independently of
any one event); if given, it must reference a real disaster (404 otherwise).

## 7. Validation

Pydantic schemas validate on the way in; the Phase 3 database CHECK
constraints validate again underneath, so a gap in one layer still can't
corrupt data — see [§11](#11-defense-in-depth-confirmed-by-mutation-testing).

- **Coordinates**: `-90 ≤ latitude ≤ 90`, `-180 ≤ longitude ≤ 180`, on every
  endpoint that accepts them.
- **Capacity / occupancy**: both `≥ 0`; `current_occupancy ≤ capacity`.
  On create, both values are in the same request, so a Pydantic
  `model_validator` checks them together. On **update** only the *given*
  fields are checked against the location's *current* stored values by the
  service (`app/services/safe_location.py`) before saving, since a request
  may change only one of the two — sending `current_occupancy: 11` against
  an existing `capacity: 10` is rejected even though `capacity` isn't in
  that request.
- **Enums**: `hazard_type`, `severity`, `status`/`type` fields only accept
  the existing enum values; anything else is a 422 before it reaches the
  service.
- **Strings**: names/titles can't be blank or whitespace-only; length caps
  match the underlying `VARCHAR` columns.
- **Foreign keys**: a hazard report or safe location naming a `disaster_id`
  that doesn't exist gets 404, not a raw foreign-key error.
- **Server-controlled fields**: `id`, `created_at`, `updated_at`,
  `created_by`/`created_by_id`, `reported_by`/`reporter_id`, and (on hazard
  creation) `status` are never schema fields on the `*Create` schemas —
  Pydantic's default `extra="ignore"` silently drops any such value a
  client sends, exactly like `RegisterRequest` already does with `role` in
  Phase 4 (tested explicitly: `test_client_cannot_set_id_or_timestamps`,
  `test_client_cannot_set_created_by`, `test_reported_by_comes_from_the_
  authenticated_user_not_the_body`, and their `safe_locations` equivalents).

### Field-name mapping

The brief's field names for `DisasterEvent` and `SafeLocation` don't match
the Phase 3 model's column names one-for-one (e.g. `name` vs. the model's
`title`). Rather than rename Phase 3 columns, the API aliases the field the
same way `UserRead.name` already aliases `full_name` (Phase 4):

| API field | Model column | Model |
|---|---|---|
| `name` | `title` | `DisasterEvent` |
| `disaster_id` | `event_id` | `HazardReport`, `SafeLocation` |
| `reported_by` | `reporter_id` | `HazardReport` |
| `type` | `location_type` | `SafeLocation` |

`is_active` (requested for `SafeLocation`) has no column: Phase 3 already
has a three-state `status` (`open`/`full`/`closed`), which is the real
lifecycle field and the one accepted on write. `is_active` is exposed as a
**read-only, computed** field (`status != closed`) and usable as a list
filter, so API responses satisfy the brief without a schema migration or two
competing sources of truth for the same thing.

The Phase 3 `HazardReport` model requires a non-blank `title`, which the
brief's field list for hazard reports didn't mention; it's a required field
on `HazardReportCreate` too.

## 8. Testing

150 new tests: `test_disasters.py` (56), `test_hazards.py` (43),
`test_safe_locations.py` (51) — the full checklist from the brief (every
role × endpoint combination, not-found, validation, filtering) plus the
lifecycle/aliasing behaviour above. `tests/disaster_helpers.py` adds
`headers_for(db, role)` and default-payload builders on top of the existing
Phase 4 `tests/auth_helpers.py`; no existing test file was changed.

```bash
cd backend
pytest                        # SQLite (default), no setup needed
```

## 9. PostgreSQL test command

```bash
TEST_DATABASE_URL=postgresql://disaster_user:disaster_pass@localhost:5432/disaster_test pytest
```

(the database name must contain `test` — the fixtures drop all tables; see
`tests/conftest.py` from Phase 3/4, unchanged).

**Actually run** against PostgreSQL 16.2 for this phase (a local instance,
since Docker wasn't available in the environment used to build this): **743
passed, 1 skipped, 1 warning** — identical to the SQLite run. The skip and
the warning both predate Phase 5 (an enum-reflection test that only applies
to one dialect, and a Starlette deprecation notice).

## 10. Mutation testing / defense in depth confirmed by mutation testing

Fifteen deliberate breaks (role checks removed, the reported-by/disaster-
existence guards removed, validation constraints deleted, exception handlers
unregistered, …) were applied one at a time and the suite re-run. All
fifteen left the system safe; nine were caught by a Phase 5 test failing.
The other six — negative capacity, latitude out of range, blank title,
occupancy over capacity on both create and update — were **not** caught by
a test failure, because removing the Pydantic-level check didn't change the
observable result: the Phase 3 database CHECK constraint underneath still
rejected the write, and the service still turned that into the same clean
`422 VALIDATION_ERROR` (confirmed by hand for the latitude case; the
response body and status code were identical with the Pydantic check
removed). This is deliberate defense in depth from Phase 3, not a gap. The
one exception was a mutation to `reported_by` that turned out to be
inapplicable: `HazardReportCreate` has no `reported_by` field at all, so
there is nothing for that value to read.

## 11. What is deferred

Everything Phase 6 onward: maps, safe routing, SOS, the rescue dashboard,
WebSockets, AI/ML, external disaster/mapping APIs, PostGIS, Redis. The full
`RescueRequest` workflow (Phase 8) is also out of scope; `RescueRequest`
itself is untouched. No DELETE endpoints, no bulk operations, no pagination
metadata beyond `limit`/`offset`, no editing a hazard report's own content
(only its status).

## 12. Docker / ports

No changes to `docker-compose.yml`, service names, ports or credentials.
Backend on `:8000`, frontend on `:3000`, docs at `:8000/docs` — all
unchanged from Phase 4. The frontend directory was not touched (byte-for-
byte identical to the Phase 4 delivery).
