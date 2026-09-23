"""Authentication endpoints: register, login, current user."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserRead
from app.services import auth as auth_service

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new citizen account",
    responses={409: {"description": "An account with this e-mail already exists"}},
)
def register(payload: RegisterRequest, db: DbSession) -> UserRead:
    """Public self-registration. Always creates a **citizen**; any ``role`` sent is ignored."""
    try:
        user = auth_service.register_user(db, payload)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from None
    return UserRead.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in and receive an access token",
    responses={401: {"description": "Invalid email or password"}},
)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    """Exchange e-mail + password for a bearer access token."""
    user = auth_service.authenticate_user(db, payload.email, payload.password)
    if user is None:
        # One generic message for unknown e-mail, wrong password, no password
        # set and inactive account alike.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id),
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the current authenticated user",
    responses={401: {"description": "Missing, invalid or expired token"}},
)
def read_current_user(current_user: CurrentUser) -> UserRead:
    """Return the account the supplied access token belongs to."""
    return UserRead.model_validate(current_user)
