"""Rescue assignment model (a team assigned to a rescue request)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ACTIVE_ASSIGNMENT_STATUSES, AssignmentStatus
from app.models.mixins import TimestampMixin, enum_type, utcnow

if TYPE_CHECKING:
    from app.models.rescue_request import RescueRequest
    from app.models.rescue_team import RescueTeam
    from app.models.user import User

_IS_ACTIVE = text(
    "status IN ({})".format(", ".join(f"'{s.value}'" for s in ACTIVE_ASSIGNMENT_STATUSES))
)


class RescueAssignment(TimestampMixin, Base):
    """A rescue team assigned to a rescue request.

    A request can have several teams (e.g. medical + water rescue), but the
    same team cannot hold two *active* assignments for the same request. A
    finished (completed/cancelled) assignment does not block re-assigning the
    team later, so history is preserved.

    Deletion policy: removed together with its request (CASCADE); the team
    cannot be deleted while assignments exist (RESTRICT); ``assigned_by_id``
    becomes NULL if that user is deleted.
    """

    __tablename__ = "rescue_assignments"
    __table_args__ = (
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= assigned_at",
            name="completed_after_assigned",
        ),
        Index(
            "uq_rescue_assignments_active_request_team",
            "request_id",
            "team_id",
            unique=True,
            postgresql_where=_IS_ACTIVE,
            sqlite_where=_IS_ACTIVE,
        ),
        Index("ix_rescue_assignments_request_id", "request_id"),
        # "What is this team currently doing?"
        Index("ix_rescue_assignments_team_id_status", "team_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("rescue_requests.id", ondelete="CASCADE"), nullable=False
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("rescue_teams.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        enum_type(AssignmentStatus, "assignment_status"),
        nullable=False,
        default=AssignmentStatus.ASSIGNED,
        server_default=AssignmentStatus.ASSIGNED.value,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    request: Mapped[RescueRequest] = relationship(back_populates="assignments")
    team: Mapped[RescueTeam] = relationship(back_populates="assignments")
    assigned_by: Mapped[User | None] = relationship(back_populates="assignments_made")
