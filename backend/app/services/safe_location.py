"""Safe location business logic."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DisasterEvent, SafeLocation, SafeLocationStatus, SafeLocationType
from app.schemas.safe_location import SafeLocationCreate, SafeLocationUpdate
from app.core.exceptions import DomainValidationError, NotFoundError


def create_safe_location(db: Session, data: SafeLocationCreate) -> SafeLocation:
    """Create a safe location.

    Raises:
        NotFoundError: ``data.disaster_id`` is given but does not exist.
    """
    if data.disaster_id is not None and db.get(DisasterEvent, data.disaster_id) is None:
        raise NotFoundError(f"Disaster event {data.disaster_id} not found")

    location = SafeLocation(
        event_id=data.disaster_id,
        name=data.name,
        location_type=data.type,
        status=data.status,
        latitude=data.latitude,
        longitude=data.longitude,
        address=data.address,
        capacity=data.capacity,
        current_occupancy=data.current_occupancy,
        contact_phone=data.contact_phone,
    )
    db.add(location)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not create safe location: invalid data") from exc
    db.refresh(location)
    return location


def get_safe_location(db: Session, location_id: int) -> SafeLocation:
    """Fetch one safe location.

    Raises:
        NotFoundError: no safe location has this id.
    """
    location = db.get(SafeLocation, location_id)
    if location is None:
        raise NotFoundError(f"Safe location {location_id} not found")
    return location


def list_safe_locations(
    db: Session,
    *,
    disaster_id: int | None = None,
    type: SafeLocationType | None = None,
    status: SafeLocationStatus | None = None,
    is_active: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[SafeLocation]:
    """List safe locations.

    ``is_active`` is a convenience filter over the real ``status`` field:
    ``True`` excludes closed locations, ``False`` returns only closed ones. If
    both ``status`` and ``is_active`` are given and disagree, the explicit
    ``status`` filter is authoritative.
    """
    stmt = select(SafeLocation)
    if disaster_id is not None:
        stmt = stmt.where(SafeLocation.event_id == disaster_id)
    if type is not None:
        stmt = stmt.where(SafeLocation.location_type == type)
    if status is not None:
        stmt = stmt.where(SafeLocation.status == status)
    elif is_active is True:
        stmt = stmt.where(SafeLocation.status != SafeLocationStatus.CLOSED)
    elif is_active is False:
        stmt = stmt.where(SafeLocation.status == SafeLocationStatus.CLOSED)
    stmt = stmt.order_by(SafeLocation.id.desc())
    stmt = stmt.offset(offset).limit(limit)
    return list(db.execute(stmt).scalars().all())


def update_safe_location(
    db: Session, location: SafeLocation, data: SafeLocationUpdate
) -> SafeLocation:
    """Apply a partial update.

    ``capacity`` and ``current_occupancy`` are validated against each other
    *after* merging with the location's current values, since a request may
    change only one of the two.

    Raises:
        DomainValidationError: the merged capacity/occupancy would be invalid.
    """
    changes = data.model_dump(exclude_unset=True)

    if "type" in changes:
        location.location_type = changes.pop("type")

    effective_capacity = changes.get("capacity", location.capacity)
    effective_occupancy = changes.get("current_occupancy", location.current_occupancy)
    if effective_occupancy > effective_capacity:
        raise DomainValidationError("current_occupancy must not exceed capacity")

    for field, value in changes.items():
        setattr(location, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError("Could not update safe location: invalid data") from exc
    db.refresh(location)
    return location
