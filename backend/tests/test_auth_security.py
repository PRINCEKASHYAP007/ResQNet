"""Security properties that span the whole authentication system."""

import logging

from sqlalchemy import inspect, text

from app.core.config import get_settings
from app.core.security import verify_password
from app.main import app
from tests.auth_helpers import TEST_PASSWORD, bearer, login, make_login_user, register

SECRET = get_settings().jwt_secret_key.get_secret_value()


def _exercise_every_endpoint(client, db):
    """Run success and failure paths of all auth endpoints; return every response."""
    make_login_user(db, email="existing@example.com")
    responses = []

    responses.append(register(client, email="sec.user@example.com", password=TEST_PASSWORD))
    responses.append(register(client, email="sec.user@example.com", password=TEST_PASSWORD))  # 409
    responses.append(register(client, email="sec.bad@example.com", password="short"))  # 422
    responses.append(register(client, email="not-an-email", password=TEST_PASSWORD))  # 422

    ok = login(client, "sec.user@example.com", TEST_PASSWORD)
    responses.append(ok)
    responses.append(login(client, "sec.user@example.com", "wrong-password-1"))  # 401
    responses.append(login(client, "nobody@example.com", TEST_PASSWORD))  # 401

    token = ok.json()["access_token"]
    responses.append(client.get("/api/v1/auth/me", headers=bearer(token)))
    responses.append(client.get("/api/v1/auth/me"))  # 401
    responses.append(client.get("/api/v1/auth/me", headers=bearer("bad.token.here")))  # 401
    return responses


# --------------------------------------------------------------------------
# password_hash / password never appear in any response
# --------------------------------------------------------------------------


def test_no_response_ever_contains_the_password_its_hash_or_the_signing_secret(client, db):
    responses = _exercise_every_endpoint(client, db)
    stored_hashes = db.execute(text("SELECT password_hash FROM users")).scalars().all()

    assert len(responses) == 10
    for response in responses:
        assert TEST_PASSWORD not in response.text
        assert "wrong-password-1" not in response.text
        assert "password_hash" not in response.text
        assert "$argon2" not in response.text
        assert SECRET not in response.text
        for stored in stored_hashes:
            assert stored is None or stored not in response.text


def test_successful_user_responses_have_no_password_fields_at_all(client, db):
    responses = _exercise_every_endpoint(client, db)
    user_bodies = [r.json() for r in responses if r.status_code in (200, 201) and "email" in r.text]

    assert user_bodies, "expected at least the register and /me responses"
    for body in user_bodies:
        assert not any("password" in key or "hash" in key for key in body)


def test_openapi_schema_exposes_no_credential_fields_on_user_responses():
    schemas = app.openapi()["components"]["schemas"]

    assert set(schemas["UserRead"]["properties"]) == {
        "id", "name", "email", "role", "is_active", "created_at"
    }
    assert set(schemas["RegisterRequest"]["properties"]) == {"name", "email", "password"}
    assert set(schemas["LoginRequest"]["properties"]) == {"email", "password"}
    assert set(schemas["TokenResponse"]["properties"]) == {"access_token", "token_type", "expires_in"}


def test_openapi_advertises_bearer_authentication_on_me():
    spec = app.openapi()
    me = spec["paths"]["/api/v1/auth/me"]["get"]

    assert me["security"], "GET /auth/me should be documented as requiring a bearer token"
    assert spec["components"]["securitySchemes"]


# --------------------------------------------------------------------------
# Plain-text passwords are never stored
# --------------------------------------------------------------------------


def test_plain_text_password_is_not_stored_anywhere_in_the_database(client, db):
    password = "Unmistakable-Passw0rd-Canary-7431"
    register(client, email="canary@example.com", name="Canary User", password=password)
    login(client, "canary@example.com", password)

    inspector = inspect(db.get_bind())
    for table in inspector.get_table_names():
        rows = db.execute(text(f"SELECT * FROM {table}")).all()  # noqa: S608 (fixed table names)
        for row in rows:
            for value in row:
                assert password not in str(value), f"plaintext password found in {table}"


def test_stored_value_is_a_verifiable_argon2_hash(client, db):
    register(client, email="verify@example.com", password=TEST_PASSWORD)

    stored = db.execute(
        text("SELECT password_hash FROM users WHERE email = 'verify@example.com'")
    ).scalar_one()

    assert stored.startswith("$argon2id$")
    assert verify_password(TEST_PASSWORD, stored)
    assert not verify_password(TEST_PASSWORD + "x", stored)


def test_two_users_with_the_same_password_get_different_hashes(client, db):
    register(client, email="twin.one@example.com", password=TEST_PASSWORD)
    register(client, email="twin.two@example.com", password=TEST_PASSWORD)

    hashes = db.execute(text("SELECT password_hash FROM users")).scalars().all()

    assert len(hashes) == 2 and hashes[0] != hashes[1]


# --------------------------------------------------------------------------
# Secrets are never logged
# --------------------------------------------------------------------------


def test_passwords_hashes_tokens_and_secret_never_reach_the_logs(client, db, caplog):
    caplog.set_level(logging.DEBUG)  # capture everything, from every logger
    password = "Log-Canary-Passw0rd-2468"

    register(client, email="logs@example.com", password=password)
    register(client, email="logs@example.com", password=password)  # duplicate -> 409
    register(client, email="logs2@example.com", password="tiny")  # validation error
    ok = login(client, "logs@example.com", password)
    login(client, "logs@example.com", "wrong-Log-Canary-1")
    token = ok.json()["access_token"]
    client.get("/api/v1/auth/me", headers=bearer(token))
    client.get("/api/v1/auth/me", headers=bearer("garbage"))
    stored_hash = db.execute(
        text("SELECT password_hash FROM users WHERE email = 'logs@example.com'")
    ).scalar_one()

    logged = caplog.text
    assert password not in logged
    assert "wrong-Log-Canary-1" not in logged
    assert stored_hash not in logged
    assert "$argon2" not in logged
    assert token not in logged
    assert SECRET not in logged


def test_unexpected_errors_do_not_leak_internals_or_secrets(client, db, monkeypatch):
    """A crash inside registration returns the generic 500 - no traceback, no secrets."""
    from app.services import auth as auth_service

    def explode(*_args, **_kwargs):
        raise RuntimeError(f"boom while hashing {TEST_PASSWORD} with {SECRET}")

    monkeypatch.setattr(auth_service, "hash_password", explode)
    from fastapi.testclient import TestClient

    safe_client = TestClient(app, raise_server_exceptions=False)
    response = safe_client.post(
        "/api/v1/auth/register",
        json={"name": "Boom", "email": "boom@example.com", "password": TEST_PASSWORD},
    )

    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "INTERNAL_ERROR",
        "message": "Internal server error",
        "details": None,
    }
    assert TEST_PASSWORD not in response.text
    assert SECRET not in response.text
    assert "Traceback" not in response.text
