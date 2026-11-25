"""SOS / rescue request endpoints."""

from typing import Annotated
from app.models import RequestPriority, RequestStatus, User, UserRole
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_roles
from app.db.session import get_db
from app.schemas.rescue_request import (
    RescueRequestCreate,
    RescueRequestRead,
)
from app.services import rescue_request as rescue_request_service

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]

ManageRescueOperations = Annotated[
    User,
    Depends(require_roles(UserRole.COORDINATOR, UserRole.ADMIN)),
]


@router.post(
    "",
    response_model=RescueRequestRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an SOS request",
    responses={404: {"description": "Referenced disaster event not found"}},
)
def create_sos_request(
    payload: RescueRequestCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> RescueRequestRead:
    """Submit an SOS request as the currently authenticated user."""

    rescue_request = rescue_request_service.create_rescue_request(
        db,
        payload,
        requester_id=current_user.id,
    )

    return RescueRequestRead.model_validate(rescue_request)


@router.get(
    "/me",
    response_model=list[RescueRequestRead],
    summary="List my SOS requests",
)
def list_my_sos_requests(
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[RescueRequestRead]:
    """Return only the authenticated user's SOS requests."""

    requests = rescue_request_service.list_my_rescue_requests(
        db,
        requester_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return [
        RescueRequestRead.model_validate(request)
        for request in requests
    ]

@router.get(
    "/operations",
    response_model=list[RescueRequestRead],
    summary="List all SOS requests for rescue operations",
)
def list_all_sos_requests(
    db: DbSession,
    _: ManageRescueOperations,
    request_status: RequestStatus | None = Query(default=None, alias="status"),
    priority: RequestPriority | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[RescueRequestRead]:
    """List all SOS requests. Allowed roles: coordinator and admin."""

    requests = rescue_request_service.list_all_rescue_requests(
        db,
        request_status=request_status,
        priority=priority,
        limit=limit,
        offset=offset,
    )

    return [
        RescueRequestRead.model_validate(request)
        for request in requests
    ]


@router.get(
    "/{request_id}",
    response_model=RescueRequestRead,
    summary="Get one of my SOS requests",
    responses={404: {"description": "Rescue request not found"}},
)
def get_my_sos_request(
    request_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> RescueRequestRead:
    """Return an SOS request only if it belongs to the current user."""

    rescue_request = rescue_request_service.get_my_rescue_request(
        db,
        request_id=request_id,
        requester_id=current_user.id,
    )

    return RescueRequestRead.model_validate(rescue_request)