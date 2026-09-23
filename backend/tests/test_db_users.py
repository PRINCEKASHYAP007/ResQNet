"""Tests for the User model."""

import pytest

from app.models import User, UserRole
from tests.helpers import make_user, rejected


def test_user_defaults(db):
    user = make_user(db, email="alice@example.com", full_name="Alice")

    assert user.id is not None
    assert user.role == UserRole.CITIZEN
    assert user.is_active is True
    assert user.phone is None
    assert user.created_at is not None
    assert user.updated_at is not None


@pytest.mark.parametrize("role", list(UserRole))
def test_every_role_can_be_stored(db, role):
    user = make_user(db, role=role)
    db.refresh(user)
    assert user.role == role


def test_email_is_trimmed_and_lowercased(db):
    user = make_user(db, email="  Alice.Smith@Example.COM ")
    assert user.email == "alice.smith@example.com"


def test_duplicate_email_is_rejected(db):
    make_user(db, email="dup@example.com")

    with rejected(db):
        make_user(db, email="dup@example.com")


def test_duplicate_email_differing_only_by_case_is_rejected(db):
    make_user(db, email="case@example.com")

    with rejected(db):
        make_user(db, email="CASE@Example.com")


def test_same_full_name_is_allowed_for_different_users(db):
    make_user(db, full_name="Sam Lee")
    assert make_user(db, full_name="Sam Lee").id is not None


@pytest.mark.parametrize("bad_email", ["no-at-sign", "", "   "])
def test_malformed_email_is_rejected(db, bad_email):
    with rejected(db):
        make_user(db, email=bad_email)


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_full_name_is_rejected(db, blank):
    with rejected(db):
        make_user(db, full_name=blank)


def test_user_can_be_deactivated_without_deleting(db):
    user = make_user(db)
    user.is_active = False
    db.commit()

    fetched = db.get(User, user.id)
    assert fetched.is_active is False


def test_user_stores_no_plaintext_credentials():
    """Only a password *hash* may be stored.

    Phase 3 asserted that no credential columns existed at all. Phase 4 adds
    ``password_hash`` (a hash, never the password), so that one name is now
    allowed; anything that could hold a plaintext password or a raw token is
    still forbidden.
    """
    columns = set(User.__table__.columns.keys())
    assert not {"password", "hashed_password", "plain_password", "token"} & columns
    assert "password_hash" in columns
