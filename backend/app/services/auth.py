"""Registration and authentication logic.

Framework-agnostic on purpose: it takes a database session and plain values and
raises domain exceptions. Turning those into HTTP responses is the router's job.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_dummy_hash, hash_password, verify_password
from app.models import User, UserRole
from app.schemas.auth import RegisterRequest


class EmailAlreadyRegisteredError(Exception):
    """An account with this e-mail address already exists."""


def normalize_email(email: str) -> str:
    """The canonical stored form of an e-mail address (trimmed, lower-case)."""
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    """Look a user up by e-mail address (case-insensitive)."""
    return db.execute(
        select(User).where(User.email == normalize_email(email))
    ).scalar_one_or_none()


def register_user(db: Session, data: RegisterRequest) -> User:
    """Create a new **citizen** account.

    The role is fixed here, in the service, and is not an input: there is no
    code path by which a public request can pick its own role. Higher roles are
    granted by administrators in a later phase.

    Raises:
        EmailAlreadyRegisteredError: the e-mail is already taken.
    """
    email = normalize_email(data.email)

    if get_user_by_email(db, email) is not None:
        raise EmailAlreadyRegisteredError

    user = User(
        email=email,
        full_name=data.name,
        password_hash=hash_password(data.password),
        role=UserRole.CITIZEN,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        # Two requests registered the same address at the same moment and lost
        # the race on the unique constraint. Report it as a duplicate - but only
        # if that really is the cause; anything else is a genuine error.
        db.rollback()
        if get_user_by_email(db, email) is not None:
            raise EmailAlreadyRegisteredError from None
        raise

    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return the user if the credentials are valid and the account is active.

    Returns ``None`` for every failure - unknown e-mail, wrong password, no
    password set, inactive account - so callers cannot tell the cases apart and
    the API cannot be used to discover which e-mails are registered.
    """
    user = get_user_by_email(db, email)

    if user is None or not user.password_hash:
        # Do the same amount of hashing work as for a real account so response
        # time does not reveal whether the e-mail exists.
        verify_password(password, get_dummy_hash())
        return None

    if not verify_password(password, user.password_hash):
        return None

    if not user.is_active:
        return None

    return user
