
"""Rescue team management business logic."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.models import (
    RescueTeam,
    TeamMember,
    TeamMemberRole,
    TeamStatus,
    TeamType,
    User,
    UserRole,
)
from app.schemas.rescue_team import RescueTeamCreate, RescueTeamUpdate


def create_rescue_team(
    db: Session,
    data: RescueTeamCreate,
) -> RescueTeam:
    """Create a new rescue team."""

    team = RescueTeam(
        name=data.name,
        team_type=data.team_type,
        status=data.status,
        contact_phone=data.contact_phone,
        latitude=data.latitude,
        longitude=data.longitude,
    )

    db.add(team)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Could not create rescue team: invalid data"
        ) from exc

    db.refresh(team)
    return team


def list_rescue_teams(
    db: Session,
    *,
    team_status: TeamStatus | None = None,
    team_type: TeamType | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[RescueTeam]:
    """List active rescue teams with optional filters."""

    stmt = select(RescueTeam).where(RescueTeam.is_active.is_(True))

    if team_status is not None:
        stmt = stmt.where(RescueTeam.status == team_status)

    if team_type is not None:
        stmt = stmt.where(RescueTeam.team_type == team_type)

    stmt = (
        stmt.order_by(RescueTeam.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.execute(stmt).scalars().all())

def list_my_rescue_teams(
    db: Session,
    user_id: int,
) -> list[RescueTeam]:
    """List active rescue teams the user belongs to."""

    stmt = (
        select(RescueTeam)
        .join(TeamMember, TeamMember.team_id == RescueTeam.id)
        .where(
            TeamMember.user_id == user_id,
            RescueTeam.is_active.is_(True),
        )
        .order_by(RescueTeam.id.desc())
    )

    return list(db.execute(stmt).scalars().all())

def get_rescue_team(
    db: Session,
    team_id: int,
) -> RescueTeam:
    """Get an active rescue team by ID."""

    team = db.get(RescueTeam, team_id)

    if team is None or not team.is_active:
        raise NotFoundError(f"Rescue team {team_id} not found")

    return team


def update_rescue_team(
    db: Session,
    team_id: int,
    data: RescueTeamUpdate,
) -> RescueTeam:
    """Update rescue team details."""

    team = get_rescue_team(db, team_id)
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        return team

    new_latitude = updates.get("latitude", team.latitude)
    new_longitude = updates.get("longitude", team.longitude)

    if (new_latitude is None) != (new_longitude is None):
        raise DomainValidationError(
            "Latitude and longitude must be provided together"
        )

    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
        if not updates["name"]:
            raise DomainValidationError("Team name cannot be blank")

    for field, value in updates.items():
        setattr(team, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Could not update rescue team: invalid data"
        ) from exc

    db.refresh(team)
    return team


def add_team_member(
    db: Session,
    team_id: int,
    user_id: int,
    role: TeamMemberRole = TeamMemberRole.MEMBER,
) -> TeamMember:
    """Add a rescuer to a team."""

    team = get_rescue_team(db, team_id)

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise NotFoundError(f"User {user_id} not found")

    if user.role != UserRole.RESCUER:
        raise DomainValidationError(
            "Only users with the RESCUER role can join a rescue team"
        )

    existing = db.execute(
        select(TeamMember).where(
            TeamMember.team_id == team_id,
            TeamMember.user_id == user_id,
        )
    ).scalar_one_or_none()

    if existing is not None:
        raise DomainValidationError(
            "This user is already a member of the team"
        )

    if role == TeamMemberRole.LEADER:
        existing_leader = db.execute(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.role == TeamMemberRole.LEADER,
            )
        ).scalar_one_or_none()

        if existing_leader is not None:
            raise DomainValidationError(
                "This team already has a leader"
            )

    member = TeamMember(
        team_id=team_id,
        user_id=user_id,
        role=role,
    )

    db.add(member)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Could not add team member: check membership constraints"
        ) from exc

    db.refresh(member)
    return member


def list_team_members(
    db: Session,
    team_id: int,
) -> list[TeamMember]:
    """List members of a rescue team."""

    get_rescue_team(db, team_id)

    stmt = (
        select(TeamMember)
        .where(TeamMember.team_id == team_id)
        .order_by(TeamMember.id.asc())
    )

    return list(db.execute(stmt).scalars().all())
