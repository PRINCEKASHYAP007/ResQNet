"""Hazard report endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_roles
from app.db.session import get_db
from app.models import HazardType, ReportStatus, SeverityLevel, User, UserRole
from app.schemas.hazard import HazardReportCreate, HazardReportRead, HazardReportStatusUpdate
from app.services import hazard as hazard_service

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
ManageHazardStatus = Annotated[
    User, Depends(require_roles(UserRole.RESCUER, UserRole.COORDINATOR, UserRole.ADMIN))
]


@router.post(
    "",
    response_model=HazardReportRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a hazard report",
    responses={404: {"description": "Referenced disaster event not found"}},
)
def create_hazard_report(
    payload: HazardReportCreate, db: DbSession, current_user: CurrentUser
) -> HazardReportRead:
    """Submit a hazard report. Any authenticated user may call this.

    ``reported_by`` is always the authenticated user, never taken from the
    request body.
    """
    report = hazard_service.create_hazard_report(db, payload, reported_by=current_user)
    return HazardReportRead.model_validate(report)


@router.get(
    "",
    response_model=list[HazardReportRead],
    summary="List hazard reports",
)
def list_hazard_reports(
    db: DbSession,
    _current_user: CurrentUser,
    disaster_id: int | None = None,
    hazard_type: HazardType | None = None,
    severity: SeverityLevel | None = None,
    status: ReportStatus | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[HazardReportRead]:
    """List hazard reports. Any authenticated user may call this."""
    reports = hazard_service.list_hazard_reports(
        db,
        disaster_id=disaster_id,
        hazard_type=hazard_type,
        severity=severity,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [HazardReportRead.model_validate(report) for report in reports]


@router.get(
    "/{hazard_id}",
    response_model=HazardReportRead,
    summary="Get a hazard report",
    responses={404: {"description": "Hazard report not found"}},
)
def get_hazard_report(
    hazard_id: int, db: DbSession, _current_user: CurrentUser
) -> HazardReportRead:
    """Return one hazard report. Any authenticated user may call this."""
    report = hazard_service.get_hazard_report(db, hazard_id)
    return HazardReportRead.model_validate(report)


@router.patch(
    "/{hazard_id}",
    response_model=HazardReportRead,
    summary="Update a hazard report's status",
    responses={404: {"description": "Hazard report not found"}},
)
def update_hazard_report_status(
    hazard_id: int,
    payload: HazardReportStatusUpdate,
    db: DbSession,
    _: ManageHazardStatus,
) -> HazardReportRead:
    """Move a hazard report through its lifecycle.

    Allowed roles: **rescuer**, **coordinator**, **admin** (not citizen).
    """
    report = hazard_service.get_hazard_report(db, hazard_id)
    report = hazard_service.update_hazard_report_status(db, report, payload)
    return HazardReportRead.model_validate(report)
