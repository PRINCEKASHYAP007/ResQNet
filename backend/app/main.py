"""FastAPI application entry point."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import (
    DomainValidationError,
    NotFoundError,
    domain_validation_exception_handler,
    http_exception_handler,
    not_found_exception_handler,
    unexpected_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging
from app.db import session
from app.middleware.request_id import RequestIDMiddleware

configure_logging()
settings = get_settings()

app = FastAPI(
    title="Multi-Hazard Disaster Response & Rescue Platform API",
    description="Backend API for disaster response platform",
    version="0.6.0",
)

app.add_middleware(RequestIDMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(
    RequestValidationError,
    validation_exception_handler,
)
app.add_exception_handler(NotFoundError, not_found_exception_handler)
app.add_exception_handler(DomainValidationError, domain_validation_exception_handler)
app.add_exception_handler(Exception, unexpected_exception_handler)

app.include_router(api_router, prefix="/api/v1")


@app.get("/")
def root():
    """Root endpoint."""
    return {
        "message": "Multi-Hazard Disaster Response & Rescue Platform API",
        "version": "0.6.0",
        "phase": "Phase 6A - Backend and Database Stabilization",
    }



@app.get("/health")
def health_check():
    """Health check endpoint."""

    db_connected = session.check_db_connection()

    return {
        "status": "healthy" if db_connected else "degraded",
        "database": "connected" if db_connected else "disconnected",
        "service": "backend",
        "phase": "Phase 6A",
    }


@app.get("/ready")
def readiness_check(request: Request):
    """Check whether the application is ready to serve requests."""

    request_id = getattr(request.state, "request_id", None)
    db_connected = session.check_db_connection()

    if not db_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not ready",
                "reason": "Database connection is unavailable",
                "request_id": request_id,
            },
        )

    tables_ready = session.check_db_tables_exist()
    if not tables_ready:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not ready",
                "reason": "Database schema is unavailable or migrations not applied",
                "request_id": request_id,
            },
        )

    return {
        "status": "ready",
    }
