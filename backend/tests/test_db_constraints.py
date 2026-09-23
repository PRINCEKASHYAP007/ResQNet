"""Rules that apply uniformly across several tables."""

import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError, StatementError

from app.models import (
    DisasterEvent,
    HazardReport,
    HazardType,
    RescueAssignment,
    RescueRequest,
    RescueTeam,
    SafeLocation,
    SeverityLevel,
    TeamMember,
    User,
)
from tests.helpers import (
    make_assignment,
    make_event,
    make_hazard_report,
    make_member,
    make_rescue_request,
    make_safe_location,
    make_team,
    make_user,
    rejected,
)

# --------------------------------------------------------------------------
# Timestamps
# --------------------------------------------------------------------------

# (label, factory taking (db), field to modify, new value)
UPDATABLE = [
    ("users", lambda db: make_user(db), "full_name", "Renamed"),
    ("disaster_events", lambda db: make_event(db), "title", "Renamed"),
    ("hazard_reports", lambda db: make_hazard_report(db), "title", "Renamed"),
    ("rescue_requests", lambda db: make_rescue_request(db), "people_count", 7),
    ("rescue_teams", lambda db: make_team(db), "name", "Renamed"),
    ("safe_locations", lambda db: make_safe_location(db), "name", "Renamed"),
    (
        "team_members",
        lambda db: make_member(db, make_team(db), make_user(db)),
        "role",
        "leader",
    ),
    (
        "rescue_assignments",
        lambda db: make_assignment(db, make_rescue_request(db), make_team(db)),
        "notes",
        "updated note",
    ),
]


@pytest.mark.parametrize(
    "label, factory, field, new_value", UPDATABLE, ids=[u[0] for u in UPDATABLE]
)
def test_timestamps_are_set_and_updated_at_moves_on_update(
    db, dialect, label, factory, field, new_value
):
    obj = factory(db)
    db.refresh(obj)
    created_before, updated_before = obj.created_at, obj.updated_at

    assert created_before is not None and updated_before is not None
    if dialect == "postgresql":
        assert created_before.tzinfo is not None, "expected timezone-aware value"

    time.sleep(0.02)
    setattr(obj, field, new_value)
    db.commit()
    db.refresh(obj)

    assert obj.created_at == created_before, "created_at must never change"
    assert obj.updated_at > updated_before, "updated_at must advance on update"


def test_raw_sql_insert_is_stamped_by_server_defaults(db):
    """Rows inserted outside the ORM still get timestamps and defaults."""
    db.execute(
        text("INSERT INTO users (email, full_name) VALUES ('raw@example.com', 'Raw')")
    )
    db.commit()

    row = db.execute(
        text("SELECT created_at, updated_at, is_active, role FROM users")
    ).one()

    assert row.created_at is not None
    assert row.updated_at is not None
    assert row.is_active in (True, 1)
    assert str(row.role) == "citizen"


# --------------------------------------------------------------------------
# Coordinates (same latitude/longitude rules on every table that has them)
# --------------------------------------------------------------------------

COORDINATE_FACTORIES = [
    ("disaster_events", make_event),
    ("hazard_reports", make_hazard_report),
    ("rescue_requests", make_rescue_request),
    ("safe_locations", make_safe_location),
    ("rescue_teams", make_team),  # coordinates optional here, range still applies
]


@pytest.mark.parametrize(
    "factory", [f for _, f in COORDINATE_FACTORIES], ids=[n for n, _ in COORDINATE_FACTORIES]
)
@pytest.mark.parametrize(
    "lat, lon",
    [(90.01, 0.0), (-90.01, 0.0), (0.0, 180.01), (0.0, -180.01), (1000.0, 1000.0)],
)
def test_out_of_range_coordinates_are_rejected(db, factory, lat, lon):
    with rejected(db):
        factory(db, latitude=lat, longitude=lon)


@pytest.mark.parametrize(
    "factory", [f for _, f in COORDINATE_FACTORIES], ids=[n for n, _ in COORDINATE_FACTORIES]
)
@pytest.mark.parametrize(
    "lat, lon", [(90.0, 180.0), (-90.0, -180.0), (0.0, 0.0), (28.6139, 77.2090)]
)
def test_boundary_and_normal_coordinates_are_accepted(db, factory, lat, lon):
    obj = factory(db, latitude=lat, longitude=lon)
    assert obj.id is not None


# --------------------------------------------------------------------------
# Enums (database-level enforcement, bypassing the ORM's own validation)
# --------------------------------------------------------------------------

# (table, enum column, factory)
ENUM_COLUMNS = [
    ("users", "role", lambda db: make_user(db)),
    ("disaster_events", "hazard_type", lambda db: make_event(db)),
    ("disaster_events", "severity", lambda db: make_event(db)),
    ("disaster_events", "status", lambda db: make_event(db)),
    ("hazard_reports", "hazard_type", lambda db: make_hazard_report(db)),
    ("hazard_reports", "severity", lambda db: make_hazard_report(db)),
    ("hazard_reports", "status", lambda db: make_hazard_report(db)),
    ("rescue_requests", "priority", lambda db: make_rescue_request(db)),
    ("rescue_requests", "status", lambda db: make_rescue_request(db)),
    ("rescue_teams", "team_type", lambda db: make_team(db)),
    ("rescue_teams", "status", lambda db: make_team(db)),
    ("team_members", "role", lambda db: make_member(db, make_team(db), make_user(db))),
    (
        "rescue_assignments",
        "status",
        lambda db: make_assignment(db, make_rescue_request(db), make_team(db)),
    ),
    ("safe_locations", "location_type", lambda db: make_safe_location(db)),
    ("safe_locations", "status", lambda db: make_safe_location(db)),
]


@pytest.mark.parametrize(
    "table, column, factory",
    ENUM_COLUMNS,
    ids=[f"{t}.{c}" for t, c, _ in ENUM_COLUMNS],
)
def test_database_rejects_values_outside_the_enum(db, table, column, factory):
    """PostgreSQL raises DataError (invalid enum input); SQLite a CHECK IntegrityError."""
    factory(db)

    with rejected(db, (IntegrityError, DataError)):
        db.execute(text(f"UPDATE {table} SET {column} = 'not_a_real_value'"))
        db.commit()


def test_orm_rejects_invalid_enum_string_before_reaching_the_database(db):
    db.add(User(email="a@example.com", full_name="A", role="wizard"))

    with rejected(db, (StatementError, LookupError)):
        db.flush()


def test_orm_accepts_plain_string_matching_an_enum_value(db):
    """Lets later API layers assign ``"rescuer"`` straight from JSON."""
    user = make_user(db, role="rescuer")
    db.refresh(user)
    assert user.role.value == "rescuer"


def test_enum_is_stored_as_lowercase_value_not_member_name(db):
    make_event(db, hazard_type=HazardType.EARTHQUAKE, severity=SeverityLevel.CRITICAL)

    row = db.execute(text("SELECT hazard_type, severity FROM disaster_events")).one()

    assert str(row.hazard_type) == "earthquake"
    assert str(row.severity) == "critical"


# --------------------------------------------------------------------------
# Foreign key integrity (a reference must point at a real row)
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model, values",
    [
        (
            DisasterEvent,
            {"title": "t", "hazard_type": "flood", "severity": "low",
             "latitude": 1, "longitude": 1, "created_by_id": 999_999},
        ),
        (
            HazardReport,
            {"title": "t", "hazard_type": "flood", "severity": "low",
             "latitude": 1, "longitude": 1, "event_id": 999_999},
        ),
        (
            HazardReport,
            {"title": "t", "hazard_type": "flood", "severity": "low",
             "latitude": 1, "longitude": 1, "reporter_id": 999_999},
        ),
        (RescueRequest, {"latitude": 1, "longitude": 1, "event_id": 999_999}),
        (RescueRequest, {"latitude": 1, "longitude": 1, "requester_id": 999_999}),
        (
            SafeLocation,
            {"name": "s", "location_type": "shelter", "latitude": 1,
             "longitude": 1, "event_id": 999_999},
        ),
        (TeamMember, {"team_id": 999_999, "user_id": 999_999}),
        (RescueAssignment, {"request_id": 999_999, "team_id": 999_999}),
    ],
    ids=[
        "event.created_by", "report.event", "report.reporter", "request.event",
        "request.requester", "safe_location.event", "member.team+user",
        "assignment.request+team",
    ],
)
def test_dangling_foreign_keys_are_rejected(db, model, values):
    with rejected(db):
        db.add(model(**values))
        db.commit()


def test_dangling_assigned_by_is_rejected(db):
    request, team = make_rescue_request(db), make_team(db)

    with rejected(db):
        make_assignment(db, request, team, assigned_by_id=999_999)


# --------------------------------------------------------------------------
# NOT NULL on required columns
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model, values, missing",
    [
        (User, {"email": "a@example.com", "full_name": "A"}, "email"),
        (User, {"email": "a@example.com", "full_name": "A"}, "full_name"),
        (DisasterEvent, {"title": "t", "hazard_type": "flood", "severity": "low",
                         "latitude": 1, "longitude": 1}, "hazard_type"),
        (DisasterEvent, {"title": "t", "hazard_type": "flood", "severity": "low",
                         "latitude": 1, "longitude": 1}, "severity"),
        (DisasterEvent, {"title": "t", "hazard_type": "flood", "severity": "low",
                         "latitude": 1, "longitude": 1}, "latitude"),
        (HazardReport, {"title": "t", "hazard_type": "flood", "severity": "low",
                        "latitude": 1, "longitude": 1}, "severity"),
        (RescueRequest, {"latitude": 1, "longitude": 1}, "latitude"),
        (RescueRequest, {"latitude": 1, "longitude": 1}, "longitude"),
        (RescueTeam, {"name": "n"}, "name"),
        (SafeLocation, {"name": "s", "location_type": "shelter",
                        "latitude": 1, "longitude": 1}, "location_type"),
    ],
)
def test_required_columns_cannot_be_null(db, model, values, missing):
    values = {k: v for k, v in values.items() if k != missing}

    with rejected(db):
        db.add(model(**values))
        db.commit()
