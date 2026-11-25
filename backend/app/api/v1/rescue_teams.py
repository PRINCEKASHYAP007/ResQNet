"""Rescue team management endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models import TeamStatus, TeamType, User, UserRole
from app.schemas.rescue_team import (
    RescueTeamCreate,
    RescueTeamRead,
    RescueTeamUpdate,
    TeamMemberCreate,
    TeamMemberRead,
)

from app.services.rescue_team import (
    add_team_member,
    create_rescue_team,
    get_rescue_team,
    list_rescue_teams,
    list_my_rescue_teams,
    list_team_members,
    update_rescue_team,
)

router = APIRouter(prefix="/rescue-teams", tags=["Rescue Teams"])




@router.post("", response_model=RescueTeamRead, status_code=201)
def create_team(
    data: RescueTeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
    require_roles(UserRole.COORDINATOR, UserRole.ADMIN)
),
):
    return create_rescue_team(db, data)


@router.get("", response_model=list[RescueTeamRead])
def get_teams(
    db: Session = Depends(get_db),
    team_status: TeamStatus | None = Query(default=None),
    team_type: TeamType | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return list_rescue_teams(
        db,
        team_status=team_status,
        team_type=team_type,
        limit=limit,
        offset=offset,
    )

@router.get("/my-teams", response_model=list[RescueTeamRead])
def get_my_teams(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.RESCUER)
    ),
):
    return list_my_rescue_teams(db, current_user.id)


@router.get("/{team_id}", response_model=RescueTeamRead)
def get_team(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return get_rescue_team(db, team_id)

@router.patch("/{team_id}", response_model=RescueTeamRead)
def update_team(
    team_id: int,
    data: RescueTeamUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
    require_roles(UserRole.COORDINATOR, UserRole.ADMIN)
),
):
    return update_rescue_team(db, team_id, data)


@router.post(
    "/{team_id}/members",
    response_model=TeamMemberRead,
    status_code=201,
)
def add_member(
    team_id: int,
    data: TeamMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
    require_roles(UserRole.COORDINATOR, UserRole.ADMIN)
),
):
    return add_team_member(
        db,
        team_id,
        data.user_id,
        data.role,
    )


@router.get(
    "/{team_id}/members",
    response_model=list[TeamMemberRead],
)
def get_members(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return list_team_members(db, team_id)