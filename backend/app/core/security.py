"""Password hashing and JWT access tokens.

This module is the only place that touches the hashing and JWT libraries, so
the rest of the application never handles raw cryptography.

Password hashing
    Argon2id via ``pwdlib``. Every hash carries its own random salt and its
    cost parameters, so verification needs nothing but the stored string.

JWT access tokens
    HMAC-signed (HS256 by default) with the following claims:

    ``sub``  the user id, as a string
    ``iat``  issued-at time
    ``exp``  expiry time

    No role, e-mail or other profile data is put in the token: authorisation
    decisions always use the *current* database row, so a demoted or
    deactivated user loses access immediately instead of when the token
    expires.

Nothing here logs passwords, hashes, tokens or the signing secret.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings, get_settings

# --------------------------------------------------------------------------
# Passwords
# --------------------------------------------------------------------------

_password_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(plain_password: str) -> str:
    """Return a salted Argon2id hash of ``plain_password``."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Check ``plain_password`` against a stored hash.

    Returns ``False`` (never raises) for a wrong password *and* for a missing,
    corrupt or unrecognised stored hash, so a bad row can only ever mean "cannot
    log in", not a server error.
    """
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except PwdlibError:
        return False


@lru_cache(maxsize=1)
def get_dummy_hash() -> str:
    """A valid hash of a random throw-away password.

    Used to spend the same amount of time verifying when the account does not
    exist, so login response time does not reveal which e-mails are registered.
    """
    return hash_password(secrets.token_urlsafe(32))


# --------------------------------------------------------------------------
# JWT
# --------------------------------------------------------------------------


class InvalidTokenError(Exception):
    """The token is malformed, badly signed, expired or lacks required claims.

    Deliberately does not say which, so callers cannot leak the reason.
    """


def create_access_token(
    subject: int | str,
    *,
    expires_delta: timedelta | None = None,
    settings: Settings | None = None,
) -> str:
    """Create a signed access token for ``subject`` (the user id)."""
    settings = settings or get_settings()
    issued_at = datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)

    claims = {
        "sub": str(subject),
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    return jwt.encode(
        claims,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str, *, settings: Settings | None = None) -> dict[str, Any]:
    """Validate ``token`` and return its claims.

    Checks the signature, the expiry, and that ``sub`` and ``exp`` are present.
    The accepted algorithm is pinned to the configured one, which defeats
    ``alg: none`` and algorithm-confusion tokens.

    Raises:
        InvalidTokenError: for any problem with the token.
    """
    settings = settings or get_settings()
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid token") from exc
