"""GET /api/v1/auth/me - the authentication dependency in action."""

import base64
import json

import jwt
import pytest
from sqlalchemy import delete, update

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import User, UserRole
from tests.auth_helpers import auth_headers, bearer, expired_token, login, make_login_user

ME = "/api/v1/auth/me"
SECRET = get_settings().jwt_secret_key.get_secret_value()
FAR_FUTURE = 9_999_999_999


def _sign(claims: dict, secret: str = SECRET, algorithm: str = "HS256") -> str:
    return jwt.encode(claims, secret, algorithm=algorithm)


def _b64(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def _assert_standard_401(response, message="Could not validate credentials"):
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    body = response.json()
    assert body["error"]["code"] == "HTTP_ERROR"
    assert body["error"]["message"] == message
    assert body["error"]["details"] is None
    assert body["request_id"]


# --------------------------------------------------------------------------
# Valid token
# --------------------------------------------------------------------------


def test_valid_token_returns_the_current_user(client, db):
    user = make_login_user(db, email="me@example.com", full_name="Emma Example")

    response = client.get(ME, headers=auth_headers(user))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user.id
    assert body["name"] == "Emma Example"
    assert body["email"] == "me@example.com"
    assert body["role"] == "citizen"
    assert body["is_active"] is True
    assert body["created_at"]


def test_response_contains_exactly_the_safe_fields(client, db):
    user = make_login_user(db)

    body = client.get(ME, headers=auth_headers(user)).json()

    assert set(body) == {"id", "name", "email", "role", "is_active", "created_at"}


def test_me_never_returns_password_material(client, db):
    user = make_login_user(db)

    response = client.get(ME, headers=auth_headers(user))

    assert "hash" not in response.text.lower()
    assert "password" not in response.text.lower()
    assert "$argon2" not in response.text


def test_full_flow_login_then_me(client, db):
    make_login_user(db, email="flow@example.com", role=UserRole.RESCUER)

    token = login(client, "flow@example.com").json()["access_token"]
    body = client.get(ME, headers=bearer(token)).json()

    assert (body["email"], body["role"]) == ("flow@example.com", "rescuer")


def test_bearer_scheme_is_case_insensitive(client, db):
    user = make_login_user(db)
    token = create_access_token(user.id)

    assert client.get(ME, headers={"Authorization": f"bearer {token}"}).status_code == 200
    assert client.get(ME, headers={"Authorization": f"BEARER {token}"}).status_code == 200


def test_each_user_only_ever_sees_their_own_account(client, db):
    first = make_login_user(db, email="first@example.com")
    second = make_login_user(db, email="second@example.com")

    assert client.get(ME, headers=auth_headers(first)).json()["email"] == "first@example.com"
    assert client.get(ME, headers=auth_headers(second)).json()["email"] == "second@example.com"


# --------------------------------------------------------------------------
# Missing / malformed credentials
# --------------------------------------------------------------------------


def test_missing_token_is_rejected(client):
    response = client.get(ME)

    _assert_standard_401(response, message="Not authenticated")


@pytest.mark.parametrize(
    "header",
    ["Bearer", "Bearer ", "Basic dXNlcjpwYXNz", "Token abc", "abc.def.ghi", ""],
    ids=["scheme-only", "scheme-space", "basic", "wrong-scheme", "no-scheme", "empty"],
)
def test_wrong_or_incomplete_authorization_header_is_rejected(client, header):
    response = client.get(ME, headers={"Authorization": header})

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


# --------------------------------------------------------------------------
# Invalid tokens
# --------------------------------------------------------------------------


@pytest.mark.parametrize("garbage", ["garbage", "a.b.c", "....", "x" * 500, "null", "undefined"])
def test_malformed_token_is_rejected(client, garbage):
    _assert_standard_401(client.get(ME, headers=bearer(garbage)))


def test_non_ascii_bytes_in_the_token_are_rejected(client):
    """Sent as raw bytes: httpx refuses non-ASCII header *strings*, real clients may not."""
    header = b"Bearer " + "é.é.é".encode("utf-8")

    _assert_standard_401(client.get(ME, headers={"Authorization": header}))


def test_token_signed_with_the_wrong_secret_is_rejected(client, db):
    user = make_login_user(db)
    forged = _sign({"sub": str(user.id), "exp": FAR_FUTURE}, secret="attacker-" + "z" * 55)

    _assert_standard_401(client.get(ME, headers=bearer(forged)))


def test_tampered_payload_is_rejected(client, db):
    victim, attacker = make_login_user(db), make_login_user(db)
    header, _payload, signature = create_access_token(attacker.id).split(".")
    forged_payload = _b64({"sub": str(victim.id), "iat": 1, "exp": FAR_FUTURE})

    _assert_standard_401(client.get(ME, headers=bearer(f"{header}.{forged_payload}.{signature}")))


def test_alg_none_token_is_rejected(client, db):
    user = make_login_user(db)
    unsigned = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': str(user.id), 'exp': FAR_FUTURE})}."

    _assert_standard_401(client.get(ME, headers=bearer(unsigned)))


def test_token_with_a_different_algorithm_is_rejected(client, db):
    user = make_login_user(db)
    token = _sign({"sub": str(user.id), "exp": FAR_FUTURE}, secret=SECRET, algorithm="HS512")

    _assert_standard_401(client.get(ME, headers=bearer(token)))


@pytest.mark.parametrize(
    "claims",
    [{"sub": "1"}, {"exp": FAR_FUTURE}, {"sub": "1", "exp": "never"}],
    ids=["no-exp", "no-sub", "bad-exp"],
)
def test_token_missing_required_claims_is_rejected(client, db, claims):
    make_login_user(db)  # user id 1 exists, so only the claims can be at fault

    _assert_standard_401(client.get(ME, headers=bearer(_sign(claims))))


# --------------------------------------------------------------------------
# Expiry
# --------------------------------------------------------------------------


def test_expired_token_is_rejected(client, db):
    user = make_login_user(db)

    _assert_standard_401(client.get(ME, headers=bearer(expired_token(user.id))))


def test_token_that_has_just_expired_is_rejected_but_a_live_one_is_not(client, db):
    from datetime import timedelta

    user = make_login_user(db)
    just_expired = create_access_token(user.id, expires_delta=timedelta(seconds=-2))
    still_valid = create_access_token(user.id, expires_delta=timedelta(minutes=5))

    assert client.get(ME, headers=bearer(just_expired)).status_code == 401
    assert client.get(ME, headers=bearer(still_valid)).status_code == 200


# --------------------------------------------------------------------------
# The account behind a valid token
# --------------------------------------------------------------------------


def test_token_for_a_nonexistent_user_is_rejected(client):
    _assert_standard_401(client.get(ME, headers=bearer(create_access_token(424242))))


def test_token_for_a_deleted_user_is_rejected(client, db):
    user = make_login_user(db)
    headers = auth_headers(user)
    assert client.get(ME, headers=headers).status_code == 200

    db.execute(delete(User).where(User.id == user.id))
    db.commit()

    _assert_standard_401(client.get(ME, headers=headers))


def test_token_for_an_inactive_user_is_rejected(client, db):
    user = make_login_user(db, is_active=False)

    _assert_standard_401(client.get(ME, headers=auth_headers(user)))


def test_deactivating_a_user_invalidates_their_existing_token_immediately(client, db):
    user = make_login_user(db)
    headers = auth_headers(user)
    assert client.get(ME, headers=headers).status_code == 200

    db.execute(update(User).where(User.id == user.id).values(is_active=False))
    db.commit()

    assert client.get(ME, headers=headers).status_code == 401


def test_role_changes_take_effect_immediately_because_the_token_holds_no_role(client, db):
    user = make_login_user(db, role=UserRole.CITIZEN)
    headers = auth_headers(user)
    assert client.get(ME, headers=headers).json()["role"] == "citizen"

    db.execute(update(User).where(User.id == user.id).values(role=UserRole.COORDINATOR))
    db.commit()

    assert client.get(ME, headers=headers).json()["role"] == "coordinator"


@pytest.mark.parametrize(
    "subject",
    ["0", "-1", "1.5", "abc", "", " 1", "1 ", "+1", "1e3", "١٢٣", str(2**31), "9" * 30, "null"],
)
def test_nonsensical_subject_claims_give_401_never_a_server_error(client, db, subject):
    make_login_user(db)

    response = client.get(ME, headers=bearer(_sign({"sub": subject, "exp": FAR_FUTURE})))

    assert response.status_code == 401


# --------------------------------------------------------------------------
# Regression: everything that was public stays public
# --------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/", "/api/v1/test", "/health"])
def test_existing_public_endpoints_do_not_require_authentication(client, path):
    assert client.get(path).status_code == 200
