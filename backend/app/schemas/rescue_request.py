"""Rescue request (SOS) schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import RequestPriority, RequestStatus


class RescueRequestCreate(BaseModel):
    """Fields a citizen can submit when creating an SOS request."""

    model_config = ConfigDict(extra="forbid")

    disaster_id: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=2000)
    people_count: int = Field(default=1, ge=1)
    priority: RequestPriority = RequestPriority.HIGH
    contact_phone: str | None = Field(default=None, max_length=32)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    address: str | None = Field(default=None, max_length=255)


    @field_validator("longitude")
    @classmethod
    def validate_coordinates(cls, longitude, info):
        latitude = info.data.get("latitude")

        if (latitude is None) != (longitude is None):
            raise ValueError(
                "Latitude and longitude must either both be provided or both be empty."
            )

        return longitude

    @field_validator("description", "contact_phone", "address")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class RescueRequestRead(BaseModel):
    """Safe response representation of an SOS request."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    disaster_id: int | None = Field(default=None, validation_alias="event_id")
    requester_id: int | None
    description: str | None
    people_count: int
    priority: RequestPriority
    status: RequestStatus
    contact_phone: str | None
    latitude: float | None
    longitude: float | None
    address: str | None
    created_at: datetime
    updated_at: datetime