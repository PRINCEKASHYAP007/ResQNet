"""Request and response schemas for the authentication endpoints."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

MIN_PASSWORD_LENGTH = 8
# Upper bound so a huge payload cannot be used to make the server burn CPU/RAM
# in the password hasher.
MAX_PASSWORD_LENGTH = 128


class RegisterRequest(BaseModel):
    """Public self-registration.

    There is deliberately **no** ``role`` field. Unknown fields (``role``,
    ``is_active``, ``password_hash`` ...) are ignored, so a client cannot
    choose its own privileges: every public registration creates a CITIZEN.
    """

    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("name")
    @classmethod
    def _name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value

    @field_validator("password")
    @classmethod
    def _password_must_not_be_blank(cls, value: str) -> str:
        # The password is otherwise kept exactly as typed (never stripped).
        if not value.strip():
            raise ValueError("Password must not be blank")
        return value


class LoginRequest(BaseModel):
    """Login with e-mail and password.

    ``email`` is a plain string rather than ``EmailStr`` on purpose: format
    problems simply fail to match an account (generic 401), and accounts whose
    address the stricter registration validator would reject (for example a
    seeded ``admin@localhost``) can still sign in.
    """

    model_config = ConfigDict(extra="ignore")

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class TokenResponse(BaseModel):
    """Successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")
