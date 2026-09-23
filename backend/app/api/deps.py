"""Reusable FastAPI dependencies for authentication and authorisation.

Typical use in a later phase::

    from app.api.deps import CurrentUser, require_roles
    from app.models import UserRole

    @router.get("/anything")                      # any signed-in user
    def anything(user: CurrentUser): ...

    @router.post("/events")                       # only these roles
    def create_event(user: User = Depends(require_roles(UserRole.COORDINATOR,
                                                        UserRole.ADMIN))): ...

Status codes: **401** = "we do not know who you are" (no / bad / expired token,
or the account no longer exists or is inactive); **403** = "we know who you
are, and you are not allowed to do this".
"""

from __future__ import annotations

from typing import Annotated, Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.models import User, UserRole

# ``auto_error=False`` so we raise the 401 ourselves (FastAPI's built-in
# behaviour for a missing header is 403). The scheme still shows up in the
# OpenAPI docs as an "Authorize" button that accepts a bearer token.
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Access token returned by POST /api/v1/auth/login",
)

# Largest value of the users.id INTEGER primary key.
_MAX_USER_ID = 2**31 - 1


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _user_id_from_claims(claims: dict) -> int:
    """Extract a valid user id from the ``sub`` claim, or raise ValueError."""
    subject = claims.get("sub")
    if not isinstance(subject, str) or not (subject.isascii() and subject.isdigit()):
        raise ValueError("sub is not a user id")
    user_id = int(subject)
    if not 0 < user_id <= _MAX_USER_ID:
        raise ValueError("sub is out of range")
    return user_id


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Resolve the ``Authorization: Bearer <token>`` header to an active user.

    The token is fully validated *before* the database is touched, and the
    database is queried exactly once (a primary-key lookup).

    Every failure after the header is present gives the same generic 401 so the
    response never reveals whether the token, the user or the account state was
    the problem.
    """
    if credentials is None:
        raise _unauthorized("Not authenticated")

    invalid = _unauthorized("Could not validate credentials")

    try:
        claims = decode_access_token(credentials.credentials)
        user_id = _user_id_from_claims(claims)
    except (InvalidTokenError, ValueError):
        raise invalid from None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise invalid

    return user


#: Annotation shorthand: ``def endpoint(user: CurrentUser): ...``
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """Build a dependency that only admits users holding one of ``roles``.

    ``require_roles(UserRole.ADMIN)`` or
    ``require_roles(UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN)``.

    The role is read from the database row loaded for this request, never from
    the token, so role changes and deactivation take effect immediately.

    Raises:
        ValueError: (at import/definition time) if no roles are given or a
            value is not a valid ``UserRole`` - a typo in a decorator should
            fail loudly at startup, not silently lock everyone out.
    """
    if not roles:
        raise ValueError("require_roles() needs at least one role")
    allowed = frozenset(UserRole(role) for role in roles)

    def dependency(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return dependency
