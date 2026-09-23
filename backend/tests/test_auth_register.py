"""POST /api/v1/auth/register."""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core.security import verify_password
from app.models import User, UserRole
from app.schemas.auth import RegisterRequest
from app.services import auth as auth_service
from tests.auth_helpers import TEST_PASSWORD, login, make_login_user, register

URL = "/api/v1/auth/register"


def _user_count(db) -> int:
    return db.execute(select(func.count()).select_from(User)).scalar_one()


# --------------------------------------------------------------------------
# Success
# --------------------------------------------------------------------------


def test_successful_registration(client, db):
    response = register(client, name="Alice Smith", email="alice@example.com")

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "name", "email", "role", "is_active", "created_at"}
    assert body["name"] == "Alice Smith"
    assert body["email"] == "alice@example.com"
    assert body["role"] == "citizen"
    assert body["is_active"] is True
    assert isinstance(body["id"], int)
    assert body["created_at"]

    stored = db.execute(select(User).where(User.email == "alice@example.com")).scalar_one()
    assert stored.id == body["id"]
    assert stored.full_name == "Alice Smith"  # the API's `name` maps to the full_name column
    assert stored.is_active is True


def test_registered_user_can_log_in_immediately(client):
    register(client, email="fresh@example.com")

    assert login(client, "fresh@example.com").status_code == 200


def test_email_is_stored_lowercase(client, db):
    response = register(client, email="Mixed.Case@Example.COM")

    assert response.status_code == 201
    assert response.json()["email"] == "mixed.case@example.com"
    assert db.execute(select(User.email)).scalar_one() == "mixed.case@example.com"


def test_name_is_trimmed(client):
    assert register(client, name="   Bob Jones  ").json()["name"] == "Bob Jones"


def test_name_of_maximum_length_is_accepted(client):
    assert register(client, name="n" * 200).status_code == 201


# --------------------------------------------------------------------------
# Password storage
# --------------------------------------------------------------------------


def test_password_is_stored_hashed_not_in_plain_text(client, db):
    password = "a-very-secret-password-1"
    register(client, email="hash.me@example.com", password=password)

    stored = db.execute(
        text("SELECT password_hash FROM users WHERE email = :e"), {"e": "hash.me@example.com"}
    ).scalar_one()

    assert stored is not None
    assert stored != password
    assert password not in stored
    assert stored.startswith("$argon2id$")
    assert verify_password(password, stored) is True
    assert verify_password("some-other-password", stored) is False


def test_password_hash_is_not_returned(client):
    response = register(client)

    assert "password" not in response.text.lower()
    assert "hash" not in response.text.lower()
    assert "$argon2" not in response.text


# --------------------------------------------------------------------------
# Duplicates
# --------------------------------------------------------------------------


def test_duplicate_email_is_rejected_with_409(client, db):
    assert register(client, email="dup@example.com").status_code == 201

    response = register(client, email="dup@example.com", name="Someone Else")

    assert response.status_code == 409
    error = response.json()
    assert error["error"]["code"] == "HTTP_ERROR"
    assert error["error"]["message"] == "An account with this email already exists"
    assert error["request_id"]
    assert _user_count(db) == 1


@pytest.mark.parametrize("variant", ["DUP@example.com", "Dup@Example.Com", "dup@EXAMPLE.COM"])
def test_duplicate_email_differing_only_by_case_is_rejected(client, db, variant):
    register(client, email="dup@example.com")

    assert register(client, email=variant).status_code == 409
    assert _user_count(db) == 1


def test_duplicate_registration_does_not_change_the_existing_account(client):
    register(client, email="owner@example.com", name="Real Owner", password=TEST_PASSWORD)

    register(client, email="owner@example.com", name="Impostor", password="impostor-password-1")

    assert login(client, "owner@example.com", TEST_PASSWORD).status_code == 200
    assert login(client, "owner@example.com", "impostor-password-1").status_code == 401


def test_registering_over_an_existing_seeded_user_is_rejected(client, db):
    make_login_user(db, email="seeded@example.com")

    assert register(client, email="seeded@example.com").status_code == 409


def test_losing_the_uniqueness_race_is_reported_as_a_duplicate(db, session_factory, monkeypatch):
    """Two simultaneous registrations: the pre-check misses, the DB constraint catches it."""
    make_login_user(db, email="race@example.com")

    real_lookup = auth_service.get_user_by_email
    calls = {"count": 0}

    def lookup_that_misses_the_first_time(session, email):
        calls["count"] += 1
        return None if calls["count"] == 1 else real_lookup(session, email)

    monkeypatch.setattr(auth_service, "get_user_by_email", lookup_that_misses_the_first_time)
    payload = RegisterRequest(name="Racer", email="race@example.com", password=TEST_PASSWORD)

    session = session_factory()
    try:
        with pytest.raises(auth_service.EmailAlreadyRegisteredError):
            auth_service.register_user(session, payload)
        # The session must be usable again after the rollback.
        assert _user_count(session) == 1
    finally:
        session.close()


def test_unrelated_integrity_errors_are_not_disguised_as_duplicates(session_factory, monkeypatch):
    session = session_factory()

    def failing_commit():
        raise IntegrityError("INSERT ...", {}, Exception("some other constraint"))

    monkeypatch.setattr(session, "commit", failing_commit)
    payload = RegisterRequest(name="Nobody", email="nobody@example.com", password=TEST_PASSWORD)

    try:
        with pytest.raises(IntegrityError):
            auth_service.register_user(session, payload)
    finally:
        session.close()


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_email",
    [
        "not-an-email",
        "missing-at-sign.example.com",
        "@example.com",
        "user@",
        "user@@example.com",
        "a b@example.com",
        "user@exa mple.com",
        "",
        ("a" * 250) + "@example.com",
    ],
)
def test_invalid_email_is_rejected(client, db, bad_email):
    response = register(client, email=bad_email)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert any("email" in detail["loc"] for detail in response.json()["error"]["details"])
    assert _user_count(db) == 0


@pytest.mark.parametrize(
    "bad_password",
    ["", "1234567", "short", "        ", "\t\t\t\t\t\t\t\t", "x" * 129],
    ids=["empty", "7-chars", "short", "8-spaces", "8-tabs", "129-chars"],
)
def test_invalid_password_is_rejected(client, db, bad_password):
    response = register(client, password=bad_password)

    assert response.status_code == 422
    assert any("password" in detail["loc"] for detail in response.json()["error"]["details"])
    assert _user_count(db) == 0


@pytest.mark.parametrize("password", ["12345678", "x" * 128, "with space  1"])
def test_password_length_boundaries_are_accepted(client, password):
    assert register(client, password=password).status_code == 201


def test_password_is_kept_exactly_as_typed_including_surrounding_spaces(client):
    password = "  spaced password  "
    register(client, email="spaces@example.com", password=password)

    assert login(client, "spaces@example.com", password).status_code == 200
    assert login(client, "spaces@example.com", password.strip()).status_code == 401


@pytest.mark.parametrize("bad_name", ["", "   ", "\t\n", "n" * 201])
def test_invalid_name_is_rejected(client, db, bad_name):
    response = register(client, name=bad_name)

    assert response.status_code == 422
    assert any("name" in detail["loc"] for detail in response.json()["error"]["details"])
    assert _user_count(db) == 0


@pytest.mark.parametrize("missing", ["name", "email", "password"])
def test_missing_required_field_is_rejected(client, missing):
    payload = {"name": "N", "email": "n@example.com", "password": TEST_PASSWORD}
    del payload[missing]

    response = client.post(URL, json=payload)

    assert response.status_code == 422
    assert any(missing in detail["loc"] for detail in response.json()["error"]["details"])


@pytest.mark.parametrize("body", [{}, [], "text", None, 5], ids=["empty", "list", "str", "null", "int"])
def test_non_object_or_empty_body_is_rejected(client, body):
    assert client.post(URL, json=body).status_code == 422


def test_wrong_field_types_are_rejected(client):
    response = client.post(URL, json={"name": 1, "email": ["a@example.com"], "password": {"x": 1}})
    assert response.status_code == 422


def test_validation_error_does_not_echo_the_password(client):
    secret = "T1ny-pw"  # 7 characters: too short, so validation fails
    response = register(client, password=secret)

    assert response.status_code == 422
    assert secret not in response.text


def test_sql_metacharacters_are_stored_literally_not_executed(client, db):
    nasty = "Robert'); DROP TABLE users;--"
    response = register(client, name=nasty, email="bobby@example.com")

    assert response.status_code == 201
    assert response.json()["name"] == nasty
    assert _user_count(db) == 1


# --------------------------------------------------------------------------
# Privilege escalation
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "role",
    ["admin", "ADMIN", "Admin", "coordinator", "rescuer", "UserRole.ADMIN", ["admin"], {"role": "admin"}, 1],
)
def test_public_registration_cannot_choose_a_role(client, db, role):
    response = register(client, email="climber@example.com", role=role)

    assert response.status_code == 201
    assert response.json()["role"] == "citizen"
    assert db.execute(select(User.role)).scalar_one() == UserRole.CITIZEN


def test_public_registration_cannot_create_an_admin_by_any_field(client, db):
    response = register(
        client,
        email="sneaky@example.com",
        role="admin",
        is_admin=True,
        is_superuser=True,
        is_active=False,
        id=9999,
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$evil$evil",
        created_at="2000-01-01T00:00:00",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "citizen"
    assert body["is_active"] is True  # not deactivated / self-chosen
    assert body["id"] != 9999
    assert not body["created_at"].startswith("2000")

    stored = db.execute(select(User)).scalar_one()
    assert stored.role == UserRole.CITIZEN
    # The client-supplied hash was ignored: the real password still works ...
    assert login(client, "sneaky@example.com", TEST_PASSWORD).status_code == 200
    assert stored.password_hash.startswith("$argon2id$")
    assert "evil" not in stored.password_hash


def test_registration_schema_exposes_no_role_field():
    assert "role" not in RegisterRequest.model_fields
    assert set(RegisterRequest.model_fields) == {"name", "email", "password"}


def test_only_citizens_exist_after_many_registrations(client, db):
    for i in range(5):
        register(client, email=f"user{i}@example.com", role="admin")

    roles = {row for row in db.execute(select(User.role)).scalars()}
    assert roles == {UserRole.CITIZEN}
