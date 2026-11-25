"""Rescue assignment business logic."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.models import (
    AssignmentStatus,
    RescueAssignment,
    RescueRequest,
    RescueTeam,
    RequestStatus,
    TeamMember,
    TeamStatus,
    User,
    UserRole,
)
from app.schemas.rescue_assignment import (
    RescueAssignmentCreate,
    RescueAssignmentStatusUpdate,
)



def create_rescue_assignment(
    db: Session,
    data: RescueAssignmentCreate,
    assigned_by: User,
) -> RescueAssignment:
    """Assign an available rescue team to an open SOS request."""

    request = db.get(RescueRequest, data.request_id)
    if request is None:
        raise NotFoundError(f"Rescue request {data.request_id} not found")

    if request.status in (RequestStatus.COMPLETED, RequestStatus.CANCELLED):
        raise DomainValidationError(
            "Cannot assign a team to a completed or cancelled request"
        )

    team = db.get(RescueTeam, data.team_id)
    if team is None or not team.is_active:
        raise NotFoundError(f"Rescue team {data.team_id} not found")

    if team.status != TeamStatus.AVAILABLE:
        raise DomainValidationError("Only available teams can be assigned")

    assignment = RescueAssignment(
        request_id=data.request_id,
        team_id=data.team_id,
        assigned_by_id=assigned_by.id,
        status=AssignmentStatus.ASSIGNED,
        notes=data.notes,
    )

    db.add(assignment)

    # Mark the team as deployed.
    team.status = TeamStatus.DEPLOYED

    if request.status == RequestStatus.PENDING:
        request.status = RequestStatus.ASSIGNED

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "This team may already have an active assignment for this request"
        ) from exc

    db.refresh(assignment)
    return assignment


def list_request_assignments(
    db: Session,
    request_id: int,
    current_user: User,
) -> list[RescueAssignment]:
    """List assignments for an SOS request with role-based access."""

    request = db.get(RescueRequest, request_id)
    if request is None:
        raise NotFoundError(f"Rescue request {request_id} not found")

    stmt = (
        select(RescueAssignment)
        .where(RescueAssignment.request_id == request_id)
        .order_by(RescueAssignment.assigned_at.desc())
    )

    # Rescuers can only see assignments for their own teams.
    if current_user.role == UserRole.RESCUER:
        stmt = stmt.join(
            TeamMember,
            TeamMember.team_id == RescueAssignment.team_id,
        ).where(
            TeamMember.user_id == current_user.id
        )

    return list(db.execute(stmt).scalars().all())


def list_team_assignments(
    db: Session,
    team_id: int,
    current_user: User,
) -> list[RescueAssignment]:
    """List assignments for a team, respecting team membership."""

    team = db.get(RescueTeam, team_id)
    if team is None or not team.is_active:
        raise NotFoundError(f"Rescue team {team_id} not found")

    if current_user.role == UserRole.RESCUER:
        membership = db.execute(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == current_user.id,
            )
        ).scalar_one_or_none()

        if membership is None:
            raise DomainValidationError(
                "You are not a member of this rescue team"
            )

    stmt = (
        select(RescueAssignment)
        .where(RescueAssignment.team_id == team_id)
        .order_by(RescueAssignment.assigned_at.desc())
    )

    return list(db.execute(stmt).scalars().all())

def get_assigned_rescue_request(
    db: Session,
    assignment_id: int,
    current_user: User,
) -> RescueRequest:
    """Get SOS details only for users authorized to view the assignment."""

    assignment = db.get(RescueAssignment, assignment_id)

    if assignment is None:
        raise NotFoundError(
            f"Assignment {assignment_id} not found"
        )

    if current_user.role == UserRole.RESCUER:
        membership = db.execute(
            select(TeamMember).where(
                TeamMember.team_id == assignment.team_id,
                TeamMember.user_id == current_user.id,
            )
        ).scalar_one_or_none()

        if membership is None:
            raise DomainValidationError(
                "You are not a member of this rescue team"
            )

    request = db.get(RescueRequest, assignment.request_id)

    if request is None:
        raise NotFoundError(
            f"Rescue request {assignment.request_id} not found"
        )

    return request


def update_assignment_status(
    db: Session,
    assignment_id: int,
    data: RescueAssignmentStatusUpdate,
    current_user: User,
) -> RescueAssignment:
    """Update assignment progress and team availability."""

    assignment = db.get(RescueAssignment, assignment_id)
    if assignment is None:
        raise NotFoundError(f"Assignment {assignment_id} not found")

    if current_user.role == UserRole.RESCUER:
        membership = db.execute(
            select(TeamMember).where(
                TeamMember.team_id == assignment.team_id,
                TeamMember.user_id == current_user.id,
            )
        ).scalar_one_or_none()

        if membership is None:
            raise DomainValidationError(
                "You are not a member of the assigned rescue team"
            )

    allowed_transitions = {
        AssignmentStatus.ASSIGNED: {
            AssignmentStatus.EN_ROUTE,
            AssignmentStatus.CANCELLED,
        },
        AssignmentStatus.EN_ROUTE: {
            AssignmentStatus.ON_SCENE,
            AssignmentStatus.CANCELLED,
        },
        AssignmentStatus.ON_SCENE: {
            AssignmentStatus.COMPLETED,
            AssignmentStatus.CANCELLED,
        },
        AssignmentStatus.COMPLETED: set(),
        AssignmentStatus.CANCELLED: set(),
    }

    if data.status not in allowed_transitions[assignment.status]:
        raise DomainValidationError(
            f"Cannot change assignment status from "
            f"{assignment.status.value} to {data.status.value}"
        )

    if data.status == AssignmentStatus.CANCELLED:
        if current_user.role not in (UserRole.COORDINATOR, UserRole.ADMIN):
            raise DomainValidationError(
                "Only coordinators and admins can cancel assignments"
            )

    assignment.status = data.status

    if data.notes is not None:
        assignment.notes = data.notes

    if data.status == AssignmentStatus.COMPLETED:
        assignment.completed_at = datetime.now(UTC)

    request = db.get(RescueRequest, assignment.request_id)
    team = db.get(RescueTeam, assignment.team_id)

    if data.status == AssignmentStatus.EN_ROUTE:
        if request.status in (
            RequestStatus.PENDING,
            RequestStatus.ASSIGNED,
        ):
            request.status = RequestStatus.IN_PROGRESS

    # Check whether other active assignments remain for this request.
    if data.status == AssignmentStatus.COMPLETED:
        active_request_assignments = db.execute(
            select(RescueAssignment.id).where(
                RescueAssignment.request_id == assignment.request_id,
                RescueAssignment.id != assignment.id,
                RescueAssignment.status.in_(
                    [
                        AssignmentStatus.ASSIGNED,
                        AssignmentStatus.EN_ROUTE,
                        AssignmentStatus.ON_SCENE,
                    ]
                ),
            )
        ).scalars().all()

        if not active_request_assignments:
            request.status = RequestStatus.COMPLETED

    # Return the team to AVAILABLE only when no other active
    # assignments remain for that team.
    if data.status in (
        AssignmentStatus.COMPLETED,
        AssignmentStatus.CANCELLED,
    ):
        active_team_assignments = db.execute(
            select(RescueAssignment.id).where(
                RescueAssignment.team_id == assignment.team_id,
                RescueAssignment.id != assignment.id,
                RescueAssignment.status.in_(
                    [
                        AssignmentStatus.ASSIGNED,
                        AssignmentStatus.EN_ROUTE,
                        AssignmentStatus.ON_SCENE,
                    ]
                ),
            )
        ).scalars().all()

        if not active_team_assignments and team is not None:
            team.status = TeamStatus.AVAILABLE

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Could not update assignment status"
        ) from exc

    db.refresh(assignment)
    return assignment