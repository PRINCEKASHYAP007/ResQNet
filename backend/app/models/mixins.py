"""Reusable building blocks shared by the ORM models."""

from datetime import datetime, timezone
from enum import Enum
from typing import Type

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, func
from sqlalchemy.orm import Mapped, mapped_column


def utcnow() -> datetime:
    """Current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Adds ``created_at`` / ``updated_at`` to a model.

    Both columns have a Python-side default (so ORM writes get microsecond
    precision) *and* a ``server_default`` (so raw SQL inserts are stamped too).
    ``updated_at`` is refreshed on every ORM UPDATE.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
        onupdate=utcnow,
    )


def enum_type(enum_cls: Type[Enum], name: str) -> SAEnum:
    """Build a SQLAlchemy ``Enum`` column type for a Python enum.

    * Stores the enum *values* (lowercase strings), not the member names.
    * Native ``ENUM`` type on PostgreSQL; ``VARCHAR`` + ``CHECK`` elsewhere,
      so the database rejects bad values on both.
    * ``validate_strings`` makes plain-string assignments fail early in Python
      instead of silently reaching the database.
    """
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [member.value for member in members],
        native_enum=True,
        create_constraint=True,
        validate_strings=True,
    )


def latlon_checks() -> tuple[CheckConstraint, CheckConstraint]:
    """Range checks for ``latitude`` / ``longitude`` columns.

    Constraints cannot be shared between tables, so this returns fresh
    instances on every call. ``NULL`` passes (SQL CHECK semantics), which is
    what we want for tables where the coordinates are optional.
    """
    return (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="lat_range"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="lon_range"),
    )


def not_blank(column: str) -> CheckConstraint:
    """Reject empty / whitespace-only strings for ``column``."""
    return CheckConstraint(f"length(trim({column})) > 0", name=f"{column}_not_blank")
