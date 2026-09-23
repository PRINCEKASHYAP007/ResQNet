"""Safe location endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_roles
from app.db.session import get_db
from app.models import SafeLocationStatus, SafeLocationType, User, UserRole
from app.schemas.safe_location import SafeLocationCreate, SafeLocationRead, SafeLocationUpdate
from app.services import safe_location as safe_location_service

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
ManageSafeLocations = Annotated[
    User, Depends(require_roles(UserRole.COORDINATOR, UserRole.ADMIN))
]


@router.post(
    "",
    response_model=SafeLocationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a safe location",
    responses={404: {"description": "Referenced disaster event not found"}},
)
def create_safe_location(
    payload: SafeLocationCreate, db: DbSession, _: ManageSafeLocations
) -> SafeLocationRead:
    """Create a safe location. Allowed roles: **coordinator**, **admin**."""
    location = safe_location_service.create_safe_location(db, payload)
    return SafeLocationRead.model_validate(location)


@router.get(
    "",
    response_model=list[SafeLocationRead],
    summary="List safe locations",
)
def list_safe_locations(
    db: DbSession,
    _current_user: CurrentUser,
    disaster_id: int | None = None,
    type: SafeLocationType | None = None,
    status: SafeLocationStatus | None = None,
    is_active: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[SafeLocationRead]:
    """List safe locations. Any authenticated user may call this."""
    locations = safe_location_service.list_safe_locations(
        db,
        disaster_id=disaster_id,
        type=type,
        status=status,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return [SafeLocationRead.model_validate(location) for location in locations]


@router.get(
    "/{location_id}",
    response_model=SafeLocationRead,
    summary="Get a safe location",
    responses={404: {"description": "Safe location not found"}},
)
def get_safe_location(
    location_id: int, db: DbSession, _current_user: CurrentUser
) -> SafeLocationRead:
    """Return one safe location. Any authenticated user may call this."""
    location = safe_location_service.get_safe_location(db, location_id)
    return SafeLocationRead.model_validate(location)


@router.patch(
    "/{location_id}",
    response_model=SafeLocationRead,
    summary="Update a safe location",
    responses={404: {"description": "Safe location not found"}},
)
def update_safe_location(
    location_id: int,
    payload: SafeLocationUpdate,
    db: DbSession,
    _: ManageSafeLocations,
) -> SafeLocationRead:
    """Partially update a safe location. Allowed roles: **coordinator**, **admin**."""
    location = safe_location_service.get_safe_location(db, location_id)
    location = safe_location_service.update_safe_location(db, location, payload)
    return SafeLocationRead.model_validate(location)
