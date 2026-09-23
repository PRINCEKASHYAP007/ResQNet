"""POST /api/v1/auth/login."""

import jwt
import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import get_dummy_hash
from app.services import auth as auth_service
from tests.auth_helpers import TEST_PASSWORD, bearer, login, make_login_user

GENERIC_MESSAGE = "Invalid email or password"


def _claims(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(
        token, settings.jwt_secret_key.get_secret_value(), algorithms=[settings.jwt_algorithm]
    )


# --------------------------------------------------------------------------
# Success
# --------------------------------------------------------------------------


def test_successful_login_returns_a_bearer_token(client, db):
    make_login_user(db, email="alice@example.com")

    response = login(client, "alice@example.com")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"].count(".") == 2
    assert body["expires_in"] == get_settings().jwt_access_token_expire_minutes * 60


def test_token_contains_the_expected_claims(client, db):
    user = make_login_user(db, email="claims@example.com")

    body = login(client, "claims@example.com").json()
    claims = _claims(body["access_token"])

    assert claims["sub"] == str(user.id)
    assert set(claims) == {"sub", "iat", "exp"}
    assert claims["exp"] - claims["iat"] == body["expires_in"]
    # Nothing sensitive or personal is embedded in the token.
    payload_text = str(claims).lower()
    for forbidden in ("password", "hash", "claims@example.com", "email", "role"):
        assert forbidden not in payload_text


def test_issued_token_grants_access_to_me(client, db):
    make_login_user(db, email="usable@example.com", full_name="Usable User")

    token = login(client, "usable@example.com").json()["access_token"]
    response = client.get("/api/v1/auth/me", headers=bearer(token))

    assert response.status_code == 200
    assert response.json()["email"] == "usable@example.com"


def test_each_user_gets_a_token_for_themselves(client, db):
    first = make_login_user(db, email="one@example.com")
    second = make_login_user(db, email="two@example.com")

    sub_one = _claims(login(client, "one@example.com").json()["access_token"])["sub"]
    sub_two = _claims(login(client, "two@example.com").json()["access_token"])["sub"]

    assert (sub_one, sub_two) == (str(first.id), str(second.id))


@pytest.mark.parametrize("typed", ["ALICE@EXAMPLE.COM", "Alice@Example.com", "  alice@example.com  "])
def test_email_is_matched_case_insensitively_and_trimmed(client, db, typed):
    make_login_user(db, email="alice@example.com")

    assert login(client, typed).status_code == 200


def test_extra_fields_in_the_request_are_ignored(client, db):
    make_login_user(db, email="extra@example.com")

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "extra@example.com", "password": TEST_PASSWORD, "role": "admin"},
    )

    assert response.status_code == 200


# --------------------------------------------------------------------------
# Failure: one generic answer for every reason
# --------------------------------------------------------------------------


def test_wrong_password_is_rejected(client, db):
    make_login_user(db, email="alice@example.com")

    response = login(client, "alice@example.com", "not-the-password-1")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == GENERIC_MESSAGE
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert "access_token" not in response.text


def test_unknown_email_is_rejected(client):
    response = login(client, "nobody@example.com")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == GENERIC_MESSAGE
    assert "access_token" not in response.text


def test_inactive_user_is_rejected_even_with_the_correct_password(client, db):
    make_login_user(db, email="gone@example.com", is_active=False)

    response = login(client, "gone@example.com", TEST_PASSWORD)

    assert response.status_code == 401
    assert response.json()["error"]["message"] == GENERIC_MESSAGE
    assert "access_token" not in response.text


def test_user_without_a_password_cannot_log_in(client, db):
    """E.g. a row created before authentication existed."""
    make_login_user(db, email="legacy@example.com", password_hash=None)

    assert login(client, "legacy@example.com", TEST_PASSWORD).status_code == 401
    assert login(client, "legacy@example.com", "").status_code == 422


@pytest.mark.parametrize("stored", ["", "garbage", "$2b$12$notarealbcrypthashvalueatall0000000000000000000000"])
def test_corrupt_stored_hash_gives_401_not_a_server_error(client, db, stored):
    user = make_login_user(db, email="corrupt@example.com")
    db.execute(text("UPDATE users SET password_hash = :h WHERE id = :i"), {"h": stored, "i": user.id})
    db.commit()

    assert login(client, "corrupt@example.com").status_code == 401


def test_all_failure_reasons_are_indistinguishable(client, db):
    """Same status, same body shape and same message for every kind of failure."""
    make_login_user(db, email="real@example.com")
    make_login_user(db, email="inactive@example.com", is_active=False)
    make_login_user(db, email="nopass@example.com", password_hash=None)

    attempts = [
        login(client, "real@example.com", "wrong-password-1"),
        login(client, "missing@example.com", TEST_PASSWORD),
        login(client, "inactive@example.com", TEST_PASSWORD),
        login(client, "nopass@example.com", TEST_PASSWORD),
    ]

    assert {r.status_code for r in attempts} == {401}
    assert len({r.json()["error"]["message"] for r in attempts}) == 1
    assert len({r.json()["error"]["code"] for r in attempts}) == 1
    assert len({tuple(sorted(r.json()["error"])) for r in attempts}) == 1


def test_password_comparison_is_exact(client, db):
    make_login_user(db, email="exact@example.com")

    assert login(client, "exact@example.com", TEST_PASSWORD.upper()).status_code == 401
    assert login(client, "exact@example.com", TEST_PASSWORD + " ").status_code == 401
    assert login(client, "exact@example.com", " " + TEST_PASSWORD).status_code == 401
    assert login(client, "exact@example.com", TEST_PASSWORD[:-1]).status_code == 401


@pytest.mark.parametrize(
    "email",
    ["' OR '1'='1", "admin'--", "x@example.com' OR 1=1 --", "%%%", "_%_", "***"],
)
def test_injection_style_input_is_just_an_unknown_account(client, db, email):
    make_login_user(db, email="victim@example.com")

    response = login(client, email, "whatever-password-1")

    assert response.status_code == 401


def test_unknown_email_still_costs_a_password_verification(client, db, monkeypatch):
    """Login timing must not reveal whether an e-mail is registered."""
    make_login_user(db, email="known@example.com")
    verified_against = []
    real_verify = auth_service.verify_password

    def spy(plain, stored):
        verified_against.append(stored)
        return real_verify(plain, stored)

    monkeypatch.setattr(auth_service, "verify_password", spy)

    login(client, "unknown@example.com")
    assert verified_against == [get_dummy_hash()]

    verified_against.clear()
    login(client, "known@example.com", "wrong-password-1")
    assert len(verified_against) == 1 and verified_against[0] != get_dummy_hash()


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "a@example.com"},
        {"password": TEST_PASSWORD},
        {"email": "a@example.com", "password": ""},
        {"email": "", "password": TEST_PASSWORD},
        {"email": "a@example.com", "password": "x" * 129},
        {"email": "e" * 256, "password": TEST_PASSWORD},
        {"email": 5, "password": TEST_PASSWORD},
        {"email": "a@example.com", "password": None},
    ],
)
def test_malformed_login_requests_are_rejected_with_422(client, payload):
    response = client.post("/api/v1/auth/login", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_never_returns_password_material(client, db):
    make_login_user(db, email="clean@example.com")

    for response in (login(client, "clean@example.com"), login(client, "clean@example.com", "bad-password-1")):
        text_lower = response.text.lower()
        assert "hash" not in text_lower
        assert "$argon2" not in response.text
        assert TEST_PASSWORD not in response.text
