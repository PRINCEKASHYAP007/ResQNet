"""Rescue assignment API endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models import User, UserRole
from app.schemas.rescue_assignment import (
    RescueAssignmentCreate,
    RescueAssignmentRead,
    RescueAssignmentStatusUpdate,
)
from app.schemas.rescue_request import RescueRequestRead
from app.services.rescue_assignment import (
    create_rescue_assignment,
    get_assigned_rescue_request,
    list_request_assignments,
    list_team_assignments,
    update_assignment_status,
)

router = APIRouter(
    prefix="/rescue-assignments",
    tags=["Rescue Assignments"],
)


@router.post("", response_model=RescueAssignmentRead, status_code=201)
def create_assignment(
    data: RescueAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.COORDINATOR, UserRole.ADMIN)
    ),
):
    return create_rescue_assignment(db, data, current_user)


@router.get("/request/{request_id}", response_model=list[RescueAssignmentRead])
def get_request_assignments(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return list_request_assignments(db, request_id, current_user)


@router.get("/team/{team_id}", response_model=list[RescueAssignmentRead])
def get_team_assignments(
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
    return list_team_assignments(db, team_id, current_user)

@router.get(
    "/{assignment_id}/request",
    response_model=RescueRequestRead,
)
def get_assignment_request(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return get_assigned_rescue_request(
        db,
        assignment_id,
        current_user,
    )


@router.patch("/{assignment_id}/status", response_model=RescueAssignmentRead)
def change_assignment_status(
    assignment_id: int,
    data: RescueAssignmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.COORDINATOR,
            UserRole.ADMIN,
            UserRole.RESCUER,
        )
    ),
):
    return update_assignment_status(
        db,
        assignment_id,
        data,
        current_user,
    )