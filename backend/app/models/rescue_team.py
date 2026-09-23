"""Rescue team model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Float, Index, String, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import TeamStatus, TeamType
from app.models.mixins import TimestampMixin, enum_type, latlon_checks, not_blank

if TYPE_CHECKING:
    from app.models.rescue_assignment import RescueAssignment
    from app.models.team_member import TeamMember


class RescueTeam(TimestampMixin, Base):
    """A team of rescuers that can be assigned to rescue requests.

    ``latitude``/``longitude`` describe the team's last known position and are
    optional, but must be provided together or not at all.
    """

    __tablename__ = "rescue_teams"
    __table_args__ = (
        UniqueConstraint("name", name="uq_rescue_teams_name"),
        *latlon_checks(),
        not_blank("name"),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) "
            "OR (latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="position_both_or_neither",
        ),
        Index("ix_rescue_teams_status", "status"),
        Index("ix_rescue_teams_team_type", "team_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    team_type: Mapped[TeamType] = mapped_column(
        enum_type(TeamType, "team_type"),
        nullable=False,
        default=TeamType.GENERAL,
        server_default=TeamType.GENERAL.value,
    )
    status: Mapped[TeamStatus] = mapped_column(
        enum_type(TeamStatus, "team_status"),
        nullable=False,
        default=TeamStatus.AVAILABLE,
        server_default=TeamStatus.AVAILABLE.value,
    )
    contact_phone: Mapped[str | None] = mapped_column(String(32))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    # Members leave with their team.
    members: Mapped[list[TeamMember]] = relationship(
        back_populates="team", cascade="all, delete-orphan", passive_deletes=True
    )
    # Assignment history is protected: a team that has assignments cannot be
    # deleted (ON DELETE RESTRICT) - close/cancel and reassign first, or
    # deactivate the team with ``is_active = False``.
    assignments: Mapped[list[RescueAssignment]] = relationship(
        back_populates="team", passive_deletes=True
    )
