"""Database seeding script for development environments.

Creates standard development accounts (Admin, Coordinator, Rescuer, Citizen)
idempotently without exposing passwords or running in production environments.
"""

from __future__ import annotations

import logging
import os
import sys

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User, UserRole

logging.basicConfig(level=logging.INFO, format="%(levelname)-5.5s [%(name)s] %(message)s")
logger = logging.getLogger("app.db.seed")


def seed_development_accounts() -> None:
    """Seed initial development users if they do not already exist."""
    settings = get_settings()

    if not settings.is_development:
        logger.warning(
            "Seeding aborted: ENVIRONMENT is '%s'. Seeding is restricted to 'development'.",
            settings.environment,
        )
        return

    accounts = [
        {
            "name": "System Administrator",
            "email": os.getenv("SEED_ADMIN_EMAIL", "admin@disaster.local"),
            "password": os.getenv("SEED_ADMIN_PASSWORD", "AdminPass@123"),
            "role": UserRole.ADMIN,
        },
        {
            "name": "Disaster Coordinator",
            "email": os.getenv("SEED_COORDINATOR_EMAIL", "coordinator@disaster.local"),
            "password": os.getenv("SEED_COORDINATOR_PASSWORD", "CoordPass@123"),
            "role": UserRole.COORDINATOR,
        },
        {
            "name": "Search & Rescue Team Lead",
            "email": os.getenv("SEED_RESCUER_EMAIL", "rescuer@disaster.local"),
            "password": os.getenv("SEED_RESCUER_PASSWORD", "RescuerPass@123"),
            "role": UserRole.RESCUER,
        },
        {
            "name": "Jane Citizen",
            "email": os.getenv("SEED_CITIZEN_EMAIL", "citizen@disaster.local"),
            "password": os.getenv("SEED_CITIZEN_PASSWORD", "CitizenPass@123"),
            "role": UserRole.CITIZEN,
        },
    ]

    db = SessionLocal()
    try:
        created_count = 0
        skipped_count = 0

        for account in accounts:
            email = account["email"].strip().lower()
            existing = db.query(User).filter(User.email == email).first()

            if existing:
                logger.info("Account '%s' (role: %s) already exists. Skipping.", email, existing.role.value)
                skipped_count += 1
            else:
                user = User(
                    full_name=account["name"],
                    email=email,
                    password_hash=hash_password(account["password"]),
                    role=account["role"],
                    is_active=True,
                )
                db.add(user)
                created_count += 1
                logger.info("Created development user: %s (role: %s)", email, account["role"].value)

        db.commit()
        logger.info(
            "Database seeding complete: %d created, %d skipped.",
            created_count,
            skipped_count,
        )
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to seed database: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed_development_accounts()
