"""Team member model (association between users and rescue teams)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import TeamMemberRole
from app.models.mixins import TimestampMixin, enum_type

if TYPE_CHECKING:
    from app.models.rescue_team import RescueTeam
    from app.models.user import User

_IS_LEADER = text("role = 'leader'")


class TeamMember(TimestampMixin, Base):
    """Membership of a user in a rescue team.

    * A user can be in a team only once.
    * A team can have at most one leader (partial unique index).
    * The row is deleted when either the team or the user is deleted.
    """

    __tablename__ = "team_members"
    __table_args__ = (
        UniqueConstraint("team_id", "user_id", name="uq_team_members_team_id_user_id"),
        Index(
            "uq_team_members_one_leader_per_team",
            "team_id",
            unique=True,
            postgresql_where=_IS_LEADER,
            sqlite_where=_IS_LEADER,
        ),
        # "Which teams is this user in?" (team_id is covered by the unique
        # constraint above.)
        Index("ix_team_members_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(
        ForeignKey("rescue_teams.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[TeamMemberRole] = mapped_column(
        enum_type(TeamMemberRole, "team_member_role"),
        nullable=False,
        default=TeamMemberRole.MEMBER,
        server_default=TeamMemberRole.MEMBER.value,
    )

    team: Mapped[RescueTeam] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="team_memberships")
