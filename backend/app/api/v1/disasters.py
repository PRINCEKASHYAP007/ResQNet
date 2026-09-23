"""Disaster event endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_roles
from app.db.session import get_db
from app.models import EventStatus, HazardType, SeverityLevel, User, UserRole
from app.schemas.disaster import DisasterEventCreate, DisasterEventRead, DisasterEventUpdate
from app.services import disaster as disaster_service

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
ManageDisasters = Annotated[User, Depends(require_roles(UserRole.COORDINATOR, UserRole.ADMIN))]


@router.post(
    "",
    response_model=DisasterEventRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a disaster event",
)
def create_disaster(
    payload: DisasterEventCreate, db: DbSession, current_user: CurrentUser, _: ManageDisasters
) -> DisasterEventRead:
    """Create a disaster event. Allowed roles: **coordinator**, **admin**."""
    event = disaster_service.create_disaster(db, payload, created_by=current_user)
    return DisasterEventRead.model_validate(event)


@router.get(
    "",
    response_model=list[DisasterEventRead],
    summary="List disaster events",
)
def list_disasters(
    db: DbSession,
    _current_user: CurrentUser,
    hazard_type: HazardType | None = None,
    severity: SeverityLevel | None = None,
    status: EventStatus | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[DisasterEventRead]:
    """List disaster events. Any authenticated user may call this."""
    events = disaster_service.list_disasters(
        db,
        hazard_type=hazard_type,
        severity=severity,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [DisasterEventRead.model_validate(event) for event in events]


@router.get(
    "/{disaster_id}",
    response_model=DisasterEventRead,
    summary="Get a disaster event",
    responses={404: {"description": "Disaster event not found"}},
)
def get_disaster(disaster_id: int, db: DbSession, _current_user: CurrentUser) -> DisasterEventRead:
    """Return one disaster event. Any authenticated user may call this."""
    event = disaster_service.get_disaster(db, disaster_id)
    return DisasterEventRead.model_validate(event)


@router.patch(
    "/{disaster_id}",
    response_model=DisasterEventRead,
    summary="Update a disaster event",
    responses={404: {"description": "Disaster event not found"}},
)
def update_disaster(
    disaster_id: int,
    payload: DisasterEventUpdate,
    db: DbSession,
    _: ManageDisasters,
) -> DisasterEventRead:
    """Partially update a disaster event. Allowed roles: **coordinator**, **admin**.

    Setting ``"status": "resolved"`` is how a disaster is resolved; no
    separate endpoint is needed.
    """
    event = disaster_service.get_disaster(db, disaster_id)
    event = disaster_service.update_disaster(db, event, payload)
    return DisasterEventRead.model_validate(event)
