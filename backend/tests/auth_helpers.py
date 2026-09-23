"""Helpers for the Phase 4 authentication tests."""

from datetime import timedelta
from functools import lru_cache

from app.core.security import create_access_token, hash_password
from app.models import User
from tests.helpers import make_user

#: Password used for every user created by ``make_login_user``.
TEST_PASSWORD = "correct-horse-battery-9"


@lru_cache(maxsize=1)
def _test_password_hash() -> str:
    # Argon2 is deliberately slow; hash the shared test password only once.
    return hash_password(TEST_PASSWORD)


def make_login_user(db, **overrides) -> User:
    """A persisted user who can log in with ``TEST_PASSWORD``."""
    overrides.setdefault("password_hash", _test_password_hash())
    return make_user(db, **overrides)


def bearer(token: str) -> dict[str, str]:
    """``Authorization`` header for ``token``."""
    return {"Authorization": f"Bearer {token}"}


def auth_headers(user: User, **token_kwargs) -> dict[str, str]:
    """Header carrying a freshly issued, valid token for ``user``."""
    return bearer(create_access_token(user.id, **token_kwargs))


def expired_token(user_id: int) -> str:
    """A correctly signed token that expired an hour ago."""
    return create_access_token(user_id, expires_delta=timedelta(hours=-1))


def login(client, email: str, password: str = TEST_PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def register(client, **overrides):
    payload = {
        "name": "Test User",
        "email": "new.user@example.com",
        "password": TEST_PASSWORD,
    }
    payload.update(overrides)
    return client.post("/api/v1/auth/register", json=payload)
