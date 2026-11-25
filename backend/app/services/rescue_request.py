"""Rescue request (SOS) business logic."""

from app.models import RequestPriority, RequestStatus
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import DomainValidationError, NotFoundError
from app.models import DisasterEvent, RescueRequest
from app.schemas.rescue_request import RescueRequestCreate


def create_rescue_request(
    db: Session,
    data: RescueRequestCreate,
    requester_id: int,
) -> RescueRequest:
    """Create an SOS request for the authenticated citizen."""

    if data.disaster_id is not None:
        disaster = db.get(DisasterEvent, data.disaster_id)
        if disaster is None:
            raise NotFoundError(
                f"Disaster event {data.disaster_id} not found"
            )

    rescue_request = RescueRequest(
        event_id=data.disaster_id,
        requester_id=requester_id,
        description=data.description,
        people_count=data.people_count,
        priority=data.priority,
        contact_phone=data.contact_phone,
        latitude=data.latitude,
        longitude=data.longitude,
        address=data.address,
    )

    db.add(rescue_request)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Could not create SOS request: invalid data"
        ) from exc

    db.refresh(rescue_request)
    return rescue_request


def list_my_rescue_requests(
    db: Session,
    requester_id: int,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[RescueRequest]:
    """Return only the authenticated citizen's SOS requests."""

    stmt = (
        select(RescueRequest)
        .where(RescueRequest.requester_id == requester_id)
        .order_by(RescueRequest.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.execute(stmt).scalars().all())


def get_my_rescue_request(
    db: Session,
    request_id: int,
    requester_id: int,
) -> RescueRequest:
    """Return one SOS request only if it belongs to the citizen."""

    stmt = select(RescueRequest).where(
        RescueRequest.id == request_id,
        RescueRequest.requester_id == requester_id,
    )

    rescue_request = db.execute(stmt).scalar_one_or_none()

    if rescue_request is None:
        raise NotFoundError(f"Rescue request {request_id} not found")

    return rescue_request


def list_all_rescue_requests(
    db: Session,
    *,
    request_status: RequestStatus | None = None,
    priority: RequestPriority | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[RescueRequest]:
    """Return all SOS requests for the operational dashboard."""

    stmt = select(RescueRequest)

    if request_status is not None:
        stmt = stmt.where(RescueRequest.status == request_status)

    if priority is not None:
        stmt = stmt.where(RescueRequest.priority == priority)

    stmt = (
        stmt
        .order_by(RescueRequest.id.desc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.execute(stmt).scalars().all())