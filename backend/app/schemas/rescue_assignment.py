"""Rescue assignment schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import AssignmentStatus


class RescueAssignmentCreate(BaseModel):
    """Schema for assigning a rescue team to an SOS request."""

    model_config = ConfigDict(extra="forbid")

    request_id: int = Field(gt=0)
    team_id: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class RescueAssignmentStatusUpdate(BaseModel):
    """Schema for updating assignment progress."""

    model_config = ConfigDict(extra="forbid")

    status: AssignmentStatus
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class RescueAssignmentRead(BaseModel):
    """Safe response representation of a rescue assignment."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: int
    team_id: int
    assigned_by_id: int | None
    status: AssignmentStatus
    assigned_at: datetime
    completed_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime