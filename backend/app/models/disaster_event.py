"""Disaster event model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import EventStatus, HazardType, SeverityLevel
from app.models.mixins import TimestampMixin, enum_type, latlon_checks, not_blank, utcnow

if TYPE_CHECKING:
    from app.models.hazard_report import HazardReport
    from app.models.rescue_request import RescueRequest
    from app.models.safe_location import SafeLocation
    from app.models.user import User


class DisasterEvent(TimestampMixin, Base):
    """A disaster (real or simulated) that reports, requests and shelters relate to.

    Location is a plain latitude/longitude centre point plus an optional radius
    in km; no spatial extension is used.
    """

    __tablename__ = "disaster_events"
    __table_args__ = (
        *latlon_checks(),
        not_blank("title"),
        CheckConstraint("radius_km > 0", name="radius_positive"),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="ended_after_started",
        ),
        Index("ix_disaster_events_status", "status"),
        Index("ix_disaster_events_hazard_type", "hazard_type"),
        Index("ix_disaster_events_started_at", "started_at"),
        Index("ix_disaster_events_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    hazard_type: Mapped[HazardType] = mapped_column(
        enum_type(HazardType, "hazard_type"), nullable=False
    )
    severity: Mapped[SeverityLevel] = mapped_column(
        enum_type(SeverityLevel, "severity_level"), nullable=False
    )
    status: Mapped[EventStatus] = mapped_column(
        enum_type(EventStatus, "event_status"),
        nullable=False,
        default=EventStatus.ACTIVE,
        server_default=EventStatus.ACTIVE.value,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    radius_km: Mapped[float | None] = mapped_column(Float)
    location_name: Mapped[str | None] = mapped_column(String(255))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=func.now(),
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    created_by: Mapped[User | None] = relationship(back_populates="created_events")
    # Reports, requests and shelters are kept if the event is deleted
    # (their event_id becomes NULL).
    hazard_reports: Mapped[list[HazardReport]] = relationship(
        back_populates="event", passive_deletes=True
    )
    rescue_requests: Mapped[list[RescueRequest]] = relationship(
        back_populates="event", passive_deletes=True
    )
    safe_locations: Mapped[list[SafeLocation]] = relationship(
        back_populates="event", passive_deletes=True
    )
