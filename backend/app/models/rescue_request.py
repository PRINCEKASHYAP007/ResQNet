"""Rescue request model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import RequestPriority, RequestStatus
from app.models.mixins import TimestampMixin, enum_type, latlon_checks

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.rescue_assignment import RescueAssignment
    from app.models.user import User


class RescueRequest(TimestampMixin, Base):
    """A call for help from a person (or on behalf of people) at a location.

    ``requester_id`` is nullable so requests phoned in on someone's behalf can
    be recorded, and so the request survives deletion of the requester.
    """

    __tablename__ = "rescue_requests"
    __table_args__ = (
        *latlon_checks(),
        CheckConstraint("people_count >= 1", name="people_count_positive"),
        # Main triage query: "open requests, most urgent first".
        Index("ix_rescue_requests_status_priority", "status", "priority"),
        Index("ix_rescue_requests_event_id", "event_id"),
        Index("ix_rescue_requests_requester_id", "requester_id"),
        Index("ix_rescue_requests_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("disaster_events.id", ondelete="SET NULL")
    )
    requester_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    description: Mapped[str | None] = mapped_column(Text)
    people_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    priority: Mapped[RequestPriority] = mapped_column(
        enum_type(RequestPriority, "request_priority"),
        nullable=False,
        default=RequestPriority.MEDIUM,
        server_default=RequestPriority.MEDIUM.value,
    )
    status: Mapped[RequestStatus] = mapped_column(
        enum_type(RequestStatus, "request_status"),
        nullable=False,
        default=RequestStatus.PENDING,
        server_default=RequestStatus.PENDING.value,
    )
    contact_phone: Mapped[str | None] = mapped_column(String(32))
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    address: Mapped[str | None] = mapped_column(String(255))

    event: Mapped[DisasterEvent | None] = relationship(back_populates="rescue_requests")
    requester: Mapped[User | None] = relationship(back_populates="rescue_requests")
    # Assignments are deleted together with their request.
    assignments: Mapped[list[RescueAssignment]] = relationship(
        back_populates="request", cascade="all, delete-orphan", passive_deletes=True
    )
