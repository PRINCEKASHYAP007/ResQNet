"""Disaster event business logic."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DisasterEvent, EventStatus, HazardType, SeverityLevel, User
from app.schemas.disaster import DisasterEventCreate, DisasterEventUpdate
from app.core.exceptions import DomainValidationError, NotFoundError


def create_disaster(db: Session, data: DisasterEventCreate, created_by: User) -> DisasterEvent:
    """Create a disaster event. ``created_by`` is always the authenticated user."""
    event = DisasterEvent(
        title=data.name,
        description=data.description,
        hazard_type=data.hazard_type,
        severity=data.severity,
        status=data.status,
        latitude=data.latitude,
        longitude=data.longitude,
        radius_km=data.radius_km,
        location_name=data.location_name,
        created_by_id=created_by.id,
    )
    if data.started_at is not None:
        event.started_at = data.started_at

    db.add(event)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not create disaster event: invalid data") from exc
    db.refresh(event)
    return event


def get_disaster(db: Session, disaster_id: int) -> DisasterEvent:
    """Fetch one disaster event.

    Raises:
        NotFoundError: no disaster event has this id.
    """
    event = db.get(DisasterEvent, disaster_id)
    if event is None:
        raise NotFoundError(f"Disaster event {disaster_id} not found")
    return event


def list_disasters(
    db: Session,
    *,
    hazard_type: HazardType | None = None,
    severity: SeverityLevel | None = None,
    status: EventStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[DisasterEvent]:
    """List disaster events, most recently started first."""
    stmt = select(DisasterEvent)
    if hazard_type is not None:
        stmt = stmt.where(DisasterEvent.hazard_type == hazard_type)
    if severity is not None:
        stmt = stmt.where(DisasterEvent.severity == severity)
    if status is not None:
        stmt = stmt.where(DisasterEvent.status == status)
    stmt = stmt.order_by(DisasterEvent.started_at.desc(), DisasterEvent.id.desc())
    stmt = stmt.offset(offset).limit(limit)
    return list(db.execute(stmt).scalars().all())


def update_disaster(
    db: Session, event: DisasterEvent, data: DisasterEventUpdate
) -> DisasterEvent:
    """Apply a partial update.

    Moving ``status`` to ``resolved`` stamps ``ended_at`` with the current
    time, unless the request already supplies an explicit ``ended_at``.
    """
    changes = data.model_dump(exclude_unset=True)

    if "name" in changes:
        event.title = changes.pop("name")

    resolving_now = (
        changes.get("status") == EventStatus.RESOLVED
        and event.status != EventStatus.RESOLVED
        and "ended_at" not in changes
    )

    for field, value in changes.items():
        setattr(event, field, value)

    if resolving_now:
        event.ended_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not update disaster event: invalid data") from exc
    db.refresh(event)
    return event
