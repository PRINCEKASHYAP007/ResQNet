"""Main API router for version 1."""

from fastapi import APIRouter
from app.api.v1.rescue_teams import router as rescue_teams_router
from app.api.v1.rescue_assignments import router as rescue_assignments_router


from app.api.v1.auth import router as auth_router
from app.api.v1.disasters import router as disasters_router
from app.api.v1.hazards import router as hazards_router
from app.api.v1.rescue_requests import router as rescue_requests_router
from app.api.v1.safe_locations import router as safe_locations_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(disasters_router, prefix="/disasters", tags=["disasters"])
api_router.include_router(hazards_router, prefix="/hazards", tags=["hazards"])
api_router.include_router(
    safe_locations_router,
    prefix="/safe-locations",
    tags=["safe-locations"],
)
api_router.include_router(
    rescue_requests_router,
    prefix="/rescue-requests",
    tags=["rescue-requests"],
)
api_router.include_router(rescue_teams_router)
api_router.include_router(rescue_assignments_router)


@api_router.get("/test")
def test_api():
    """Verify that API v1 is working."""
    return {"message": "API v1 is working"}