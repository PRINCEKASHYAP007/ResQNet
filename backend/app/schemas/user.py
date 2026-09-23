"""User schemas shared across the API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole


class UserRead(BaseModel):
    """The public, safe representation of a user.

    Built explicitly from a whitelist of fields: ``password_hash`` (and any
    future internal column) can never leak into a response by accident.

    The API calls the display name ``name``; the database column is
    ``full_name``, hence the validation alias.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str = Field(validation_alias="full_name")
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
