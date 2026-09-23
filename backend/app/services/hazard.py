"""Hazard report business logic."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DisasterEvent, HazardReport, HazardType, ReportStatus, SeverityLevel, User
from app.schemas.hazard import HazardReportCreate, HazardReportStatusUpdate
from app.core.exceptions import DomainValidationError, NotFoundError


def create_hazard_report(
    db: Session, data: HazardReportCreate, reported_by: User
) -> HazardReport:
    """Submit a hazard report against an existing disaster event.

    Raises:
        NotFoundError: ``data.disaster_id`` does not reference a real event.
    """
    if db.get(DisasterEvent, data.disaster_id) is None:
        raise NotFoundError(f"Disaster event {data.disaster_id} not found")

    report = HazardReport(
        event_id=data.disaster_id,
        reporter_id=reported_by.id,
        title=data.title,
        description=data.description,
        hazard_type=data.hazard_type,
        severity=data.severity,
        latitude=data.latitude,
        longitude=data.longitude,
        location_name=data.location_name,
    )
    db.add(report)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not create hazard report: invalid data") from exc
    db.refresh(report)
    return report


def get_hazard_report(db: Session, hazard_id: int) -> HazardReport:
    """Fetch one hazard report.

    Raises:
        NotFoundError: no hazard report has this id.
    """
    report = db.get(HazardReport, hazard_id)
    if report is None:
        raise NotFoundError(f"Hazard report {hazard_id} not found")
    return report


def list_hazard_reports(
    db: Session,
    *,
    disaster_id: int | None = None,
    hazard_type: HazardType | None = None,
    severity: SeverityLevel | None = None,
    status: ReportStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[HazardReport]:
    """List hazard reports, most recently created first."""
    stmt = select(HazardReport)
    if disaster_id is not None:
        stmt = stmt.where(HazardReport.event_id == disaster_id)
    if hazard_type is not None:
        stmt = stmt.where(HazardReport.hazard_type == hazard_type)
    if severity is not None:
        stmt = stmt.where(HazardReport.severity == severity)
    if status is not None:
        stmt = stmt.where(HazardReport.status == status)
    stmt = stmt.order_by(HazardReport.created_at.desc(), HazardReport.id.desc())
    stmt = stmt.offset(offset).limit(limit)
    return list(db.execute(stmt).scalars().all())


def update_hazard_report_status(
    db: Session, report: HazardReport, data: HazardReportStatusUpdate
) -> HazardReport:
    """Move a hazard report to a new status."""
    report.status = data.status
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not update hazard report: invalid data") from exc
    db.refresh(report)
    return report
