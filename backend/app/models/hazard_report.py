"""Hazard report model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import HazardType, ReportStatus, SeverityLevel
from app.models.mixins import TimestampMixin, enum_type, latlon_checks, not_blank

if TYPE_CHECKING:
    from app.models.disaster_event import DisasterEvent
    from app.models.user import User


class HazardReport(TimestampMixin, Base):
    """A hazard observed and reported by a user.

    A report may exist before it is linked to an event (``event_id`` is
    nullable) and survives deletion of the event or of its reporter.
    """

    __tablename__ = "hazard_reports"
    __table_args__ = (
        *latlon_checks(),
        not_blank("title"),
        Index("ix_hazard_reports_event_id_status", "event_id", "status"),
        Index("ix_hazard_reports_reporter_id", "reporter_id"),
        Index("ix_hazard_reports_status", "status"),
        Index("ix_hazard_reports_hazard_type", "hazard_type"),
        Index("ix_hazard_reports_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("disaster_events.id", ondelete="SET NULL")
    )
    reporter_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    hazard_type: Mapped[HazardType] = mapped_column(
        enum_type(HazardType, "hazard_type"), nullable=False
    )
    severity: Mapped[SeverityLevel] = mapped_column(
        enum_type(SeverityLevel, "severity_level"), nullable=False
    )
    status: Mapped[ReportStatus] = mapped_column(
        enum_type(ReportStatus, "report_status"),
        nullable=False,
        default=ReportStatus.PENDING,
        server_default=ReportStatus.PENDING.value,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_name: Mapped[str | None] = mapped_column(String(255))

    event: Mapped[DisasterEvent | None] = relationship(back_populates="hazard_reports")
    reporter: Mapped[User | None] = relationship(back_populates="hazard_reports")
