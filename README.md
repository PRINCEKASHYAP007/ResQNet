# Multi-Hazard Disaster Response & Rescue Platform

An integrated emergency management and disaster coordination platform designed to handle multi-hazard event reporting, triage, safe location mapping, and rescue operations.

## Architecture

- **Backend:** FastAPI (Python 3.12/3.14), SQLAlchemy 2.0 ORM, Pydantic v2.
- **Database:** PostgreSQL 16 (production/docker) & in-memory SQLite (automated testing).
- **Migrations:** Alembic 1.14+ (single source of truth for schema management).
- **Authentication:** Argon2id password hashing via `pwdlib`, stateless HMAC JWT (`PyJWT`), role-based access control (Citizen, Rescuer, Coordinator, Admin).
- **Frontend:** Next.js 15, React 19, TypeScript.

---

## Getting Started

### Prerequisites

- [Docker](https://www.docker.com/) & Docker Compose
- [Python 3.12+](https://www.python.org/)
- [Node.js 20+](https://nodejs.org/) (optional for local frontend development)

---

## Environment Configuration

Copy the example environment files:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

### Key Environment Variables (`backend/.env`)

| Variable | Description | Default (Dev) |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://disaster_user:disaster_pass@postgres:5432/disaster_db` |
| `JWT_SECRET_KEY` | Signing key for JWT access tokens | Development placeholder (must change for production) |
| `JWT_ALGORITHM` | HMAC signing algorithm (`HS256`, `HS384`, `HS512`) | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifespan in minutes | `30` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:3000` |
| `ENVIRONMENT` | Runtime environment (`development` or `production`) | `development` |
| `LOG_LEVEL` | Application logging level | `INFO` |

---

## Running with Docker Compose

To start all services (PostgreSQL, FastAPI Backend, Next.js Frontend):

```bash
docker compose up -d
```

Service URLs:
- **Frontend:** `http://localhost:3000`
- **Backend API:** `http://localhost:8000`
- **Swagger / OpenAPI Documentation:** `http://localhost:8000/docs`
- **PostgreSQL Database:** `localhost:5432`

---

## Database Migrations (Alembic)

The platform uses Alembic as the single source of truth for the database schema.

### Applying Migrations

Run migrations against the running PostgreSQL container:

```bash
docker compose exec backend alembic upgrade head
```

Or locally with a virtualenv:

```bash
cd backend
alembic upgrade head
```

### Checking Migration History & Current Version

```bash
# Check current database revision
docker compose exec backend alembic current

# View migration history
docker compose exec backend alembic history --verbose
```

### Generating a New Migration

```bash
docker compose exec backend alembic revision --autogenerate -m "describe_changes_here"
```

---

## Development Database Seeding

To seed standard development accounts (Admin, Coordinator, Rescuer, and Citizen) for local development:

```bash
docker compose exec backend python -m app.db.seed
```

### Default Demo Accounts (Local Development Only)

> **Important:** The credentials below are **strictly for local development and testing**. Never use these credentials in staging or production environments.

| Role | Email (Local Dev Only) | Password (Local Dev Only) | Allowed Capabilities |
|---|---|---|---|
| **Admin** | `admin@disaster.local` | `AdminPass@123` | Full system access, disaster & shelter management |
| **Coordinator** | `coordinator@disaster.local` | `CoordPass@123` | Create/update disasters, manage safe locations, triage hazards |
| **Rescuer** | `rescuer@disaster.local` | `RescuerPass@123` | View events, triage/update hazard report status |
| **Citizen** | `citizen@disaster.local` | `CitizenPass@123` | View events/locations, submit hazard reports |

> **Note:** Seeding is strictly idempotent (safe to run multiple times) and strictly development-only. The seed script automatically refuses to run whenever `ENVIRONMENT` is not set to `development`, and it cannot be enabled in production through an environment-variable override.

---

## Running Tests

### Backend Unit & Integration Tests

The test suite runs by default against an isolated in-memory SQLite database, requiring zero external infrastructure:

```bash
# Inside the Docker container
docker compose exec backend pytest

# Or locally from the backend folder
cd backend
pytest
```

### Running Tests Against PostgreSQL

```bash
docker compose exec backend bash -c "TEST_DATABASE_URL=postgresql://disaster_user:disaster_pass@postgres:5432/disaster_test pytest"
```

### Live API Verification Script

To verify registration, login, disaster creation, hazard reporting, and safe location queries against the live database:

```bash
docker compose exec backend python tests/verify_live_api.py
```

---

## Troubleshooting

### 1. `relation "users" does not exist` (HTTP 500)
**Cause:** PostgreSQL was initialized without applying migrations.
**Fix:** Run `docker compose exec backend alembic upgrade head` and seed development accounts with `docker compose exec backend python -m app.db.seed`.

### 2. `/ready` returns HTTP 503 `status: not ready`
**Cause:** Either the database connection is unreachable or essential tables have not yet been migrated.
**Fix:** Check `docker compose logs postgres` and ensure `alembic upgrade head` has succeeded.

### 3. Insecure JWT Secret Refused in Non-Development
**Cause:** If `ENVIRONMENT` is set to anything other than `development`, the backend refuses to start with placeholder secrets.
**Fix:** Generate a cryptographically secure 64-character secret and set it in your environment:
```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```
