"""Schema-level tests: inspect what actually exists in the database."""

import re

import pytest
from sqlalchemy import inspect

import app.models as models
from app.db.base import Base

EXPECTED_TABLES = {
    "users",
    "disaster_events",
    "hazard_reports",
    "rescue_requests",
    "rescue_teams",
    "team_members",
    "rescue_assignments",
    "safe_locations",
}

# (table, column, referred table, ON DELETE policy)
FOREIGN_KEYS = [
    ("disaster_events", "created_by_id", "users", "SET NULL"),
    ("hazard_reports", "event_id", "disaster_events", "SET NULL"),
    ("hazard_reports", "reporter_id", "users", "SET NULL"),
    ("rescue_requests", "event_id", "disaster_events", "SET NULL"),
    ("rescue_requests", "requester_id", "users", "SET NULL"),
    ("team_members", "team_id", "rescue_teams", "CASCADE"),
    ("team_members", "user_id", "users", "CASCADE"),
    ("rescue_assignments", "request_id", "rescue_requests", "CASCADE"),
    ("rescue_assignments", "team_id", "rescue_teams", "RESTRICT"),
    ("rescue_assignments", "assigned_by_id", "users", "SET NULL"),
    ("safe_locations", "event_id", "disaster_events", "SET NULL"),
]

# (table, index name, columns, unique)
INDEXES = [
    ("users", "ix_users_role", ["role"], False),
    ("disaster_events", "ix_disaster_events_status", ["status"], False),
    ("disaster_events", "ix_disaster_events_hazard_type", ["hazard_type"], False),
    ("disaster_events", "ix_disaster_events_started_at", ["started_at"], False),
    ("disaster_events", "ix_disaster_events_lat_lon", ["latitude", "longitude"], False),
    ("hazard_reports", "ix_hazard_reports_event_id_status", ["event_id", "status"], False),
    ("hazard_reports", "ix_hazard_reports_reporter_id", ["reporter_id"], False),
    ("hazard_reports", "ix_hazard_reports_status", ["status"], False),
    ("hazard_reports", "ix_hazard_reports_hazard_type", ["hazard_type"], False),
    ("hazard_reports", "ix_hazard_reports_lat_lon", ["latitude", "longitude"], False),
    ("rescue_requests", "ix_rescue_requests_status_priority", ["status", "priority"], False),
    ("rescue_requests", "ix_rescue_requests_event_id", ["event_id"], False),
    ("rescue_requests", "ix_rescue_requests_requester_id", ["requester_id"], False),
    ("rescue_requests", "ix_rescue_requests_lat_lon", ["latitude", "longitude"], False),
    ("rescue_teams", "ix_rescue_teams_status", ["status"], False),
    ("rescue_teams", "ix_rescue_teams_team_type", ["team_type"], False),
    ("team_members", "ix_team_members_user_id", ["user_id"], False),
    ("team_members", "uq_team_members_one_leader_per_team", ["team_id"], True),
    ("rescue_assignments", "ix_rescue_assignments_request_id", ["request_id"], False),
    ("rescue_assignments", "ix_rescue_assignments_team_id_status", ["team_id", "status"], False),
    (
        "rescue_assignments",
        "uq_rescue_assignments_active_request_team",
        ["request_id", "team_id"],
        True,
    ),
    ("safe_locations", "ix_safe_locations_type_status", ["location_type", "status"], False),
    ("safe_locations", "ix_safe_locations_event_id", ["event_id"], False),
    ("safe_locations", "ix_safe_locations_lat_lon", ["latitude", "longitude"], False),
]

# (table, constraint name, columns)
UNIQUE_CONSTRAINTS = [
    ("users", "uq_users_email", ["email"]),
    ("rescue_teams", "uq_rescue_teams_name", ["name"]),
    ("team_members", "uq_team_members_team_id_user_id", ["team_id", "user_id"]),
]

# PostgreSQL native enum type name -> Python enum
PG_ENUMS = {
    "user_role": models.UserRole,
    "hazard_type": models.HazardType,
    "severity_level": models.SeverityLevel,
    "event_status": models.EventStatus,
    "report_status": models.ReportStatus,
    "request_priority": models.RequestPriority,
    "request_status": models.RequestStatus,
    "team_type": models.TeamType,
    "team_status": models.TeamStatus,
    "team_member_role": models.TeamMemberRole,
    "assignment_status": models.AssignmentStatus,
    "safe_location_type": models.SafeLocationType,
    "safe_location_status": models.SafeLocationStatus,
}


def test_metadata_contains_exactly_the_phase3_tables():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_database_contains_all_tables(engine):
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_session_module_still_exposes_the_same_base():
    """Phase 2 code imported ``Base`` from app.db.session; that must keep working."""
    from app.db.session import Base as session_base

    assert session_base is Base


@pytest.mark.parametrize("table", sorted(EXPECTED_TABLES))
def test_integer_primary_key_named_id(engine, table):
    pk = inspect(engine).get_pk_constraint(table)
    assert pk["constrained_columns"] == ["id"]
    assert pk["name"] == f"pk_{table}"


@pytest.mark.parametrize("table", sorted(EXPECTED_TABLES))
def test_every_table_has_non_null_timestamps(engine, table):
    columns = {c["name"]: c for c in inspect(engine).get_columns(table)}
    for name in ("created_at", "updated_at"):
        assert name in columns, f"{table}.{name} missing"
        assert columns[name]["nullable"] is False
        assert columns[name]["default"] is not None, "server default missing"
        # timezone-aware in the model definition
        assert Base.metadata.tables[table].c[name].type.timezone is True


@pytest.mark.parametrize("table, column, referred, on_delete", FOREIGN_KEYS)
def test_foreign_key_targets_and_delete_policy(engine, table, column, referred, on_delete):
    fks = inspect(engine).get_foreign_keys(table)
    matching = [fk for fk in fks if fk["constrained_columns"] == [column]]

    assert len(matching) == 1, f"expected one FK on {table}.{column}"
    fk = matching[0]
    assert fk["referred_table"] == referred
    assert fk["referred_columns"] == ["id"]
    assert (fk["options"].get("ondelete") or "").upper() == on_delete
    assert fk["name"] == f"fk_{table}_{column}_{referred}"


def test_no_foreign_keys_exist_beyond_the_documented_ones(engine):
    inspector = inspect(engine)
    found = {
        (table, fk["constrained_columns"][0])
        for table in EXPECTED_TABLES
        for fk in inspector.get_foreign_keys(table)
    }
    assert found == {(t, c) for t, c, _, _ in FOREIGN_KEYS}


@pytest.mark.parametrize("table, name, columns, unique", INDEXES)
def test_expected_indexes_exist(engine, table, name, columns, unique):
    indexes = {ix["name"]: ix for ix in inspect(engine).get_indexes(table)}

    assert name in indexes, f"index {name} missing on {table}"
    assert indexes[name]["column_names"] == columns
    assert bool(indexes[name]["unique"]) is unique


@pytest.mark.parametrize("table, name, columns", UNIQUE_CONSTRAINTS)
def test_expected_unique_constraints_exist(engine, table, name, columns):
    constraints = {
        c["name"]: c for c in inspect(engine).get_unique_constraints(table)
    }
    assert name in constraints
    assert constraints[name]["column_names"] == columns


def test_check_constraints_are_named_with_the_table_prefix():
    """Every CHECK constraint must be named ``ck_<table>_<something>``."""
    for table in Base.metadata.tables.values():
        for constraint in table.constraints:
            if constraint.__class__.__name__ == "CheckConstraint":
                assert constraint.name is not None, f"unnamed CHECK on {table.name}"
                assert str(constraint.name).startswith(f"ck_{table.name}_")


def test_all_identifiers_fit_postgresql_63_char_limit():
    for table in Base.metadata.tables.values():
        names = [ix.name for ix in table.indexes]
        names += [str(c.name) for c in table.constraints if c.name]
        for name in names:
            assert len(name) <= 63, f"{name} is {len(name)} chars"


# --- enums -----------------------------------------------------------------


@pytest.mark.parametrize("enum_cls", sorted(set(PG_ENUMS.values()), key=lambda e: e.__name__))
def test_enum_values_are_lowercase_snake_case(enum_cls):
    for member in enum_cls:
        assert re.fullmatch(r"[a-z]+(_[a-z]+)*", member.value), member


def test_postgres_native_enum_types_match_python_enums(engine, dialect):
    if dialect != "postgresql":
        pytest.skip("native ENUM types only exist on PostgreSQL")

    db_enums = {e["name"]: list(e["labels"]) for e in inspect(engine).get_enums()}

    assert set(PG_ENUMS) <= set(db_enums)
    for type_name, enum_cls in PG_ENUMS.items():
        assert db_enums[type_name] == [m.value for m in enum_cls], type_name


def test_sqlite_enums_are_enforced_by_check_constraints(engine, dialect):
    if dialect != "sqlite":
        pytest.skip("CHECK-based enum fallback only applies to SQLite")

    checks = inspect(engine).get_check_constraints("users")
    assert any(c["name"] == "ck_users_user_role" for c in checks)
