"""Safe location model (shelters, hospitals, evacuation points, depots)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SafeLocationStatus, SafeLocationType
from app.models.mixins import TimestampMixin, enum_type, latlon_checks, not_blank

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent


class SafeLocation(TimestampMixin, Base):
    """A place people can go to for safety or help.

    ``event_id`` is optional: a hospital exists independently of any event,
    while an emergency shelter may be opened for a specific one.
    """

    __tablename__ = "safe_locations"
    __table_args__ = (
        *latlon_checks(),
        not_blank("name"),
        CheckConstraint("capacity >= 0", name="capacity_non_negative"),
        CheckConstraint("current_occupancy >= 0", name="occupancy_non_negative"),
        CheckConstraint(
            "current_occupancy <= capacity", name="occupancy_within_capacity"
        ),
        Index("ix_safe_locations_type_status", "location_type", "status"),
        Index("ix_safe_locations_event_id", "event_id"),
        Index("ix_safe_locations_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("disaster_events.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    location_type: Mapped[SafeLocationType] = mapped_column(
        enum_type(SafeLocationType, "safe_location_type"), nullable=False
    )
    status: Mapped[SafeLocationStatus] = mapped_column(
        enum_type(SafeLocationStatus, "safe_location_status"),
        nullable=False,
        default=SafeLocationStatus.OPEN,
        server_default=SafeLocationStatus.OPEN.value,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str | None] = mapped_column(String(255))
    capacity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    current_occupancy: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    contact_phone: Mapped[str | None] = mapped_column(String(32))

    event: Mapped[DisasterEvent | None] = relationship(back_populates="safe_locations")
