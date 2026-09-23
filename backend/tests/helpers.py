"""Factories and helpers for the database tests.

Every ``make_*`` factory persists (commits) a valid object using sensible
defaults; pass keyword arguments to override any column. Committing inside the
factory means later rollbacks (needed after an expected database error) do not
discard the test's setup data.
"""

import itertools
from contextlib import contextmanager

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    DisasterEvent,
    HazardReport,
    HazardType,
    RescueAssignment,
    RescueRequest,
    RescueTeam,
    SafeLocation,
    SafeLocationType,
    SeverityLevel,
    TeamMember,
    User,
)

_sequence = itertools.count(1)

# A valid point (Delhi) used as the default location everywhere.
DEFAULT_LAT = 28.6139
DEFAULT_LON = 77.2090


def _persist(db: Session, obj):
    db.add(obj)
    db.commit()
    return obj


def make_user(db: Session, **overrides) -> User:
    n = next(_sequence)
    values = {"email": f"user{n}@example.com", "full_name": f"User {n}"}
    return _persist(db, User(**{**values, **overrides}))


def make_event(db: Session, **overrides) -> DisasterEvent:
    n = next(_sequence)
    values = {
        "title": f"Event {n}",
        "hazard_type": HazardType.FLOOD,
        "severity": SeverityLevel.HIGH,
        "latitude": DEFAULT_LAT,
        "longitude": DEFAULT_LON,
    }
    return _persist(db, DisasterEvent(**{**values, **overrides}))


def make_hazard_report(db: Session, **overrides) -> HazardReport:
    n = next(_sequence)
    values = {
        "title": f"Report {n}",
        "hazard_type": HazardType.FLOOD,
        "severity": SeverityLevel.MODERATE,
        "latitude": DEFAULT_LAT,
        "longitude": DEFAULT_LON,
    }
    return _persist(db, HazardReport(**{**values, **overrides}))


def make_rescue_request(db: Session, **overrides) -> RescueRequest:
    values = {"latitude": DEFAULT_LAT, "longitude": DEFAULT_LON}
    return _persist(db, RescueRequest(**{**values, **overrides}))


def make_team(db: Session, **overrides) -> RescueTeam:
    n = next(_sequence)
    values = {"name": f"Team {n}"}
    return _persist(db, RescueTeam(**{**values, **overrides}))


def make_member(db: Session, team: RescueTeam, user: User, **overrides) -> TeamMember:
    return _persist(db, TeamMember(team_id=team.id, user_id=user.id, **overrides))


def make_assignment(
    db: Session, request: RescueRequest, team: RescueTeam, **overrides
) -> RescueAssignment:
    return _persist(
        db, RescueAssignment(request_id=request.id, team_id=team.id, **overrides)
    )


def make_safe_location(db: Session, **overrides) -> SafeLocation:
    n = next(_sequence)
    values = {
        "name": f"Shelter {n}",
        "location_type": SafeLocationType.SHELTER,
        "latitude": DEFAULT_LAT,
        "longitude": DEFAULT_LON,
        "capacity": 100,
    }
    return _persist(db, SafeLocation(**{**values, **overrides}))


@contextmanager
def rejected(db: Session, exc=IntegrityError):
    """Assert the wrapped block is rejected, then roll the session back.

    A failed statement leaves the transaction unusable (notably on
    PostgreSQL), so the rollback is part of the helper.
    """
    with pytest.raises(exc):
        yield
    db.rollback()
