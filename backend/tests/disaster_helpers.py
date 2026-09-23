"""Helpers for the Phase 5 (disaster management) API tests."""

from app.models import UserRole
from tests.auth_helpers import auth_headers, make_login_user

#: A valid point (Delhi), reused wherever a request needs coordinates.
LAT, LON = 28.6139, 77.2090


def make_role_user(db, role: UserRole, **overrides):
    """A persisted, logged-in user with the given role."""
    return make_login_user(db, role=role, **overrides)


def headers_for(db, role: UserRole, **overrides) -> dict[str, str]:
    """Auth headers for a fresh user with the given role."""
    return auth_headers(make_role_user(db, role, **overrides))


def disaster_payload(**overrides) -> dict:
    payload = {
        "name": "Test Flood",
        "hazard_type": "flood",
        "severity": "high",
        "latitude": LAT,
        "longitude": LON,
    }
    payload.update(overrides)
    return payload


def hazard_payload(disaster_id: int, **overrides) -> dict:
    payload = {
        "disaster_id": disaster_id,
        "title": "Flooded road",
        "hazard_type": "flood",
        "severity": "moderate",
        "latitude": LAT,
        "longitude": LON,
    }
    payload.update(overrides)
    return payload


def safe_location_payload(**overrides) -> dict:
    payload = {
        "name": "Test Shelter",
        "type": "shelter",
        "latitude": LAT,
        "longitude": LON,
        "capacity": 100,
        "current_occupancy": 0,
    }
    payload.update(overrides)
    return payload
