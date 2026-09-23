"""User model.

Credentials: only a password *hash* is ever stored (``password_hash``), never
the password itself. The column is nullable so that users created without a
password (e.g. rows that pre-date authentication) exist but cannot log in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Index, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.models.enums import UserRole
from app.models.mixins import TimestampMixin, enum_type, not_blank

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.hazard_report import HazardReport
    from app.models.rescue_assignment import RescueAssignment
    from app.models.rescue_request import RescueRequest
    from app.models.team_member import TeamMember


class User(TimestampMixin, Base):
    """A person using the platform (citizen, rescuer, coordinator or admin)."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint("email LIKE '%@%'", name="email_format"),
        not_blank("full_name"),
        Index("ix_users_role", "role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32))
    # Argon2id hash string (~100 chars). NULL => the account has no password
    # and cannot log in. Never returned by the API.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        enum_type(UserRole, "user_role"),
        nullable=False,
        default=UserRole.CITIZEN,
        server_default=UserRole.CITIZEN.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    # Records that outlive the user: the FK is set to NULL on user deletion.
    created_events: Mapped[list[DisasterEvent]] = relationship(
        back_populates="created_by", passive_deletes=True
    )
    hazard_reports: Mapped[list[HazardReport]] = relationship(
        back_populates="reporter", passive_deletes=True
    )
    rescue_requests: Mapped[list[RescueRequest]] = relationship(
        back_populates="requester", passive_deletes=True
    )
    assignments_made: Mapped[list[RescueAssignment]] = relationship(
        back_populates="assigned_by", passive_deletes=True
    )
    # Memberships are meaningless without the user: deleted with them.
    team_memberships: Mapped[list[TeamMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    @validates("email")
    def _normalise_email(self, _key: str, value: str) -> str:
        """Store e-mail addresses trimmed and lower-cased."""
        return value.strip().lower()
