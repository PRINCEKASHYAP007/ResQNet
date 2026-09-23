"""Safe location schemas.

The database column is ``event_id``; the API calls it ``disaster_id``.
Likewise ``location_type`` is exposed as ``type``. Same aliasing pattern as
``app/schemas/user.py``.

The Phase 3 model has no boolean ``is_active`` column; it has a three-state
``status`` (open / full / closed), which is the real lifecycle field and the
one accepted on write. ``is_active`` is exposed on read as a convenience,
derived as ``status != closed`` — see ``DisasterEventRead`` sibling docs and
``docs/PHASE_5_DISASTER_MANAGEMENT.md`` for the reasoning.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.models.enums import SafeLocationStatus, SafeLocationType

MAX_NAME_LENGTH = 200
MAX_ADDRESS_LENGTH = 255
MAX_PHONE_LENGTH = 32


class SafeLocationCreate(BaseModel):
    """Create a safe location. Allowed roles: COORDINATOR, ADMIN.

    ``id`` and the timestamps are always server-controlled and are not
    fields on this schema.
    """

    model_config = ConfigDict(extra="ignore")

    disaster_id: int | None = None
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    type: SafeLocationType
    status: SafeLocationStatus = SafeLocationStatus.OPEN
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    address: str | None = Field(default=None, max_length=MAX_ADDRESS_LENGTH)
    capacity: int = Field(default=0, ge=0)
    current_occupancy: int = Field(default=0, ge=0)
    contact_phone: str | None = Field(default=None, max_length=MAX_PHONE_LENGTH)

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("address", "contact_phone")
    @classmethod
    def _blank_optional_to_none(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _occupancy_within_capacity(self) -> "SafeLocationCreate":
        if self.current_occupancy > self.capacity:
            raise ValueError("current_occupancy must not exceed capacity")
        return self


class SafeLocationUpdate(BaseModel):
    """Partial update. Allowed roles: COORDINATOR, ADMIN.

    Every field is optional; only the fields present in the request are
    changed. ``capacity`` / ``current_occupancy`` are checked against each
    other *after* merging with the location's current values (see the
    service), since a request may change only one of the two.
    """

    model_config = ConfigDict(extra="ignore")

    name: str | None = Field(default=None, min_length=1, max_length=MAX_NAME_LENGTH)
    type: SafeLocationType | None = None
    status: SafeLocationStatus | None = None
    address: str | None = Field(default=None, max_length=MAX_ADDRESS_LENGTH)
    capacity: int | None = Field(default=None, ge=0)
    current_occupancy: int | None = Field(default=None, ge=0)
    contact_phone: str | None = Field(default=None, max_length=MAX_PHONE_LENGTH)

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class SafeLocationRead(BaseModel):
    """The public representation of a safe location."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    disaster_id: int | None = Field(default=None, validation_alias="event_id")
    name: str
    type: SafeLocationType = Field(validation_alias="location_type")
    status: SafeLocationStatus
    latitude: float
    longitude: float
    address: str | None
    capacity: int
    current_occupancy: int
    contact_phone: str | None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_active(self) -> bool:
        """Convenience view of ``status``: ``True`` unless the location is closed."""
        return self.status != SafeLocationStatus.CLOSED
