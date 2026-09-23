"""Centralized exceptions and exception handlers for the FastAPI application."""

import logging

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class NotFoundError(Exception):
    """A referenced record does not exist.

    Framework-agnostic: the service layer raises this and has no knowledge of
    HTTP. ``not_found_exception_handler`` (registered in ``app.main``)
    translates it into the standard 404 error envelope.
    """

    def __init__(self, message: str = "Resource not found"):
        self.message = message
        super().__init__(message)


class DomainValidationError(Exception):
    """A business-rule violation that is not a request-shape validation error.

    For example: an update that, merged with the record's current values,
    would put ``current_occupancy`` above ``capacity``. Translated by
    ``domain_validation_exception_handler`` into the standard 422 envelope,
    with code ``VALIDATION_ERROR`` - the same code Pydantic-driven validation
    errors use, since both are "the request cannot be applied as given".
    """

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


async def not_found_exception_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    """Handle a missing-record error raised by the service layer."""

    request_id = getattr(request.state, "request_id", None)

    return JSONResponse(
        status_code=404,
        content={
            "error": {
                "code": "NOT_FOUND",
                "message": exc.message,
                "details": None,
            },
            "request_id": request_id,
        },
    )


async def domain_validation_exception_handler(
    request: Request, exc: DomainValidationError
) -> JSONResponse:
    """Handle a business-rule validation error raised by the service layer."""

    request_id = getattr(request.state, "request_id", None)

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": exc.message,
                "details": None,
            },
            "request_id": request_id,
        },
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    """Handle FastAPI HTTP exceptions consistently."""

    request_id = getattr(request.state, "request_id", None)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "HTTP_ERROR",
                "message": str(exc.detail),
                "details": None,
            },
            "request_id": request_id,
        },
        # Preserve headers set by the raiser, notably ``WWW-Authenticate`` on 401.
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle request validation errors consistently."""

    request_id = getattr(request.state, "request_id", None)

    details = [
        {
            "loc": list(error.get("loc", [])),
            "msg": error.get("msg", ""),
            "type": error.get("type", ""),
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": details,
            },
            "request_id": request_id,
        },
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected exceptions without exposing internal details."""

    request_id = getattr(request.state, "request_id", None)

    logger.exception(
        "Unexpected internal error",
        extra={"request_id": request_id},
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Internal server error",
                "details": None,
            },
            "request_id": request_id,
        },
    )
