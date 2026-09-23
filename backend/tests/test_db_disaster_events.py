"""Tests for the DisasterEvent model."""

from datetime import datetime, timedelta, timezone

import pytest

from app.models import EventStatus, HazardType, SeverityLevel
from tests.helpers import (
    make_event,
    make_hazard_report,
    make_rescue_request,
    make_safe_location,
    make_user,
    rejected,
)


def test_event_defaults(db):
    event = make_event(db)
    db.refresh(event)

    assert event.id is not None
    assert event.status == EventStatus.ACTIVE
    assert event.started_at is not None
    assert event.ended_at is None
    assert event.radius_km is None
    assert event.created_by is None


@pytest.mark.parametrize("hazard", list(HazardType))
def test_every_hazard_type_can_be_stored(db, hazard):
    event = make_event(db, hazard_type=hazard)
    db.refresh(event)
    assert event.hazard_type == hazard


@pytest.mark.parametrize("severity", list(SeverityLevel))
def test_every_severity_can_be_stored(db, severity):
    event = make_event(db, severity=severity)
    db.refresh(event)
    assert event.severity == severity


@pytest.mark.parametrize("status", list(EventStatus))
def test_every_status_can_be_stored(db, status):
    event = make_event(db, status=status)
    db.refresh(event)
    assert event.status == status


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_title_is_rejected(db, blank):
    with rejected(db):
        make_event(db, title=blank)


@pytest.mark.parametrize("radius", [0, -1, -0.5])
def test_non_positive_radius_is_rejected(db, radius):
    with rejected(db):
        make_event(db, radius_km=radius)


def test_positive_radius_is_accepted(db):
    assert make_event(db, radius_km=25.5).radius_km == 25.5


def test_ended_before_started_is_rejected(db):
    started = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

    with rejected(db):
        make_event(db, started_at=started, ended_at=started - timedelta(hours=1))


def test_ended_after_or_equal_to_started_is_accepted(db):
    started = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

    make_event(db, started_at=started, ended_at=started)
    make_event(db, started_at=started, ended_at=started + timedelta(days=2))


def test_event_records_its_creator(db):
    coordinator = make_user(db, role="coordinator")
    event = make_event(db, created_by_id=coordinator.id)
    db.refresh(event)

    assert event.created_by.id == coordinator.id
    assert [e.id for e in coordinator.created_events] == [event.id]


def test_event_exposes_related_records(db):
    event = make_event(db)
    report = make_hazard_report(db, event_id=event.id)
    request = make_rescue_request(db, event_id=event.id)
    shelter = make_safe_location(db, event_id=event.id)
    db.refresh(event)

    assert [r.id for r in event.hazard_reports] == [report.id]
    assert [r.id for r in event.rescue_requests] == [request.id]
    assert [s.id for s in event.safe_locations] == [shelter.id]
