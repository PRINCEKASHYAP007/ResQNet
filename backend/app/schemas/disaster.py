"""Disaster event schemas.

The API's headline field is called ``name``; the database column is
``title`` (the same aliasing pattern already used for ``User.name`` /
``full_name`` in ``app/schemas/user.py``).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import EventStatus, HazardType, SeverityLevel

MAX_NAME_LENGTH = 200
MAX_LOCATION_NAME_LENGTH = 255
MAX_DESCRIPTION_LENGTH = 5000


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    return value


class DisasterEventCreate(BaseModel):
    """Create a disaster event. Allowed roles: COORDINATOR, ADMIN.

    ``id``, ``created_by``, ``created_at`` and ``updated_at`` are always
    server-controlled: they are not fields on this schema, so any such value
    sent by a client is silently dropped rather than accepted.
    """

    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION_LENGTH)
    hazard_type: HazardType
    severity: SeverityLevel
    status: EventStatus = EventStatus.ACTIVE
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    radius_km: float | None = Field(default=None, gt=0)
    location_name: str | None = Field(default=None, max_length=MAX_LOCATION_NAME_LENGTH)
    started_at: datetime | None = None

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        return _not_blank(value)

    @field_validator("description", "location_name")
    @classmethod
    def _blank_optional_to_none(cls, value: str | None) -> str | None:
        # An explicitly blank optional string ("") is treated as "not given".
        if value is not None and not value.strip():
            return None
        return value


class DisasterEventUpdate(BaseModel):
    """Partial update. Allowed roles: COORDINATOR, ADMIN.

    Every field is optional; only the fields actually present in the request
    are changed. Setting ``status`` to ``resolved`` without an explicit
    ``ended_at`` stamps ``ended_at`` with the current time (see the service).
    """

    model_config = ConfigDict(extra="ignore")

    name: str | None = Field(default=None, min_length=1, max_length=MAX_NAME_LENGTH)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION_LENGTH)
    hazard_type: HazardType | None = None
    severity: SeverityLevel | None = None
    status: EventStatus | None = None
    radius_km: float | None = Field(default=None, gt=0)
    location_name: str | None = Field(default=None, max_length=MAX_LOCATION_NAME_LENGTH)
    ended_at: datetime | None = None

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str | None) -> str | None:
        return _not_blank(value) if value is not None else value


class DisasterEventRead(BaseModel):
    """The public representation of a disaster event."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str = Field(validation_alias="title")
    description: str | None
    hazard_type: HazardType
    severity: SeverityLevel
    status: EventStatus
    latitude: float
    longitude: float
    radius_km: float | None
    location_name: str | None
    started_at: datetime
    ended_at: datetime | None
    created_by_id: int | None
    created_at: datetime
    updated_at: datetime
