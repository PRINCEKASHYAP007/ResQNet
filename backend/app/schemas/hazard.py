"""Hazard report schemas.

The database column is ``event_id``; the API calls it ``disaster_id`` (the
disaster the hazard was reported against). Likewise ``reporter_id`` is
exposed as ``reported_by``. Same aliasing pattern as ``app/schemas/user.py``.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import HazardType, ReportStatus, SeverityLevel

MAX_TITLE_LENGTH = 200
MAX_LOCATION_NAME_LENGTH = 255
MAX_DESCRIPTION_LENGTH = 5000


class HazardReportCreate(BaseModel):
    """Submit a hazard report. Any authenticated role may submit one.

    ``id``, ``reported_by`` and the timestamps are always server-controlled:
    ``reported_by`` is taken from the authenticated user, never from the
    request body, and is not a field on this schema.

    The underlying model requires a short ``title`` in addition to the
    fields the brief names (``disaster_id``, ``hazard_type``, ``description``,
    ``latitude``, ``longitude``, ``severity``); it is required here too.
    """

    model_config = ConfigDict(extra="ignore")

    disaster_id: int
    title: str = Field(min_length=1, max_length=MAX_TITLE_LENGTH)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION_LENGTH)
    hazard_type: HazardType
    severity: SeverityLevel
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_name: str | None = Field(default=None, max_length=MAX_LOCATION_NAME_LENGTH)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("description", "location_name")
    @classmethod
    def _blank_optional_to_none(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None
        return value


class HazardReportStatusUpdate(BaseModel):
    """Move a hazard report through its lifecycle.

    Allowed roles: RESCUER, COORDINATOR, ADMIN. This is deliberately the
    *only* field here: status management is an operational action, distinct
    from editing the report's own content (which this phase does not expose).
    """

    model_config = ConfigDict(extra="ignore")

    status: ReportStatus


class HazardReportRead(BaseModel):
    """The public representation of a hazard report."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    disaster_id: int | None = Field(default=None, validation_alias="event_id")
    reported_by: int | None = Field(default=None, validation_alias="reporter_id")
    title: str
    description: str | None
    hazard_type: HazardType
    severity: SeverityLevel
    status: ReportStatus
    latitude: float
    longitude: float
    location_name: str | None
    created_at: datetime
    updated_at: datetime
