# Phase 3 — Database Design & Implementation

SQLAlchemy 2.0 models for the core domain. No authentication, JWT, maps,
routing, WebSockets, AI/ML, Redis or PostGIS is involved: locations are plain
`latitude` / `longitude` floats.

## Entity relationships

```mermaid
erDiagram
    users ||--o{ disaster_events : "created_by (SET NULL)"
    users ||--o{ hazard_reports : "reporter (SET NULL)"
    users ||--o{ rescue_requests : "requester (SET NULL)"
    users ||--o{ team_members : "CASCADE"
    users ||--o{ rescue_assignments : "assigned_by (SET NULL)"
    disaster_events ||--o{ hazard_reports : "SET NULL"
    disaster_events ||--o{ rescue_requests : "SET NULL"
    disaster_events ||--o{ safe_locations : "SET NULL"
    rescue_teams ||--o{ team_members : "CASCADE"
    rescue_teams ||--o{ rescue_assignments : "RESTRICT"
    rescue_requests ||--o{ rescue_assignments : "CASCADE"
```

## Tables

| Table | Purpose | Notable constraints |
|---|---|---|
| `users` | People on the platform (citizen / rescuer / coordinator / admin) | unique lower-cased email; e-mail must contain `@`; non-blank name. `password_hash` (nullable) was added in Phase 4 — see [PHASE_4_AUTHENTICATION.md](PHASE_4_AUTHENTICATION.md) |
| `disaster_events` | A disaster, real or simulated | lat/lon ranges; `radius_km > 0`; `ended_at >= started_at`; non-blank title |
| `hazard_reports` | Hazards reported by users | lat/lon ranges; event and reporter optional |
| `rescue_requests` | Calls for help | lat/lon ranges; `people_count >= 1`; requester optional |
| `rescue_teams` | Teams that can be assigned | unique name; position lat+lon both set or both null |
| `team_members` | User ↔ team membership | unique `(team_id, user_id)`; **max one leader per team** (partial unique index) |
| `rescue_assignments` | A team assigned to a request | **one active assignment per `(request, team)`** (partial unique index); `completed_at >= assigned_at` |
| `safe_locations` | Shelters, hospitals, evacuation points, depots | `capacity >= 0`; `0 <= current_occupancy <= capacity` |

Every table has an integer `id` primary key and timezone-aware `created_at` /
`updated_at` (Python-side default **and** `server_default now()`;
`updated_at` refreshes on every ORM update).

## Enums

Stored as lowercase values. Native `ENUM` types on PostgreSQL; `VARCHAR` +
`CHECK` on SQLite. Defined in `backend/app/models/enums.py`.

`user_role`, `hazard_type`, `severity_level`, `event_status`, `report_status`,
`request_priority`, `request_status`, `team_type`, `team_status`,
`team_member_role`, `assignment_status`, `safe_location_type`,
`safe_location_status`.

## Delete policy

| Deleting… | Effect |
|---|---|
| a **user** | their events / reports / requests / assignments are **kept** (reference → NULL); their team memberships are removed |
| an **event** | its reports, requests and safe locations are **kept** (reference → NULL) |
| a **rescue request** | its assignments are removed |
| a **team** | its memberships are removed; **blocked** if it has any assignment (history is protected) — use `is_active = False` instead |

## Running the database tests

```bash
cd backend
pytest                       # in-memory SQLite, no setup needed
```

Against PostgreSQL (the production target; also checks native ENUM types).
With the docker-compose Postgres running:

```bash
docker compose exec postgres createdb -U disaster_user disaster_test
TEST_DATABASE_URL=postgresql://disaster_user:disaster_pass@localhost:5432/disaster_test pytest
```

The tests drop all tables, so `TEST_DATABASE_URL` must name a database
containing `test`; anything else is refused.

## Known limitations / next steps

* **No migrations yet.** Nothing creates the tables in the docker-compose
  database automatically. Until a migration tool (e.g. Alembic) is added, a
  one-off `Base.metadata.create_all(engine)` (after `import app.models`) creates
  the schema. Constraint and index names are deterministic to make that
  migration clean.
* **Enum ordering:** PostgreSQL orders enum columns by declaration order
  (`low < medium < high < critical`) but SQLite orders them alphabetically.
  Do not rely on `ORDER BY priority`; sort explicitly in queries.
* **Adding an enum value** on PostgreSQL requires `ALTER TYPE … ADD VALUE`.
* Bounding-box location queries use the `(latitude, longitude)` indexes; true
  spatial queries are left to a future PostGIS phase.
