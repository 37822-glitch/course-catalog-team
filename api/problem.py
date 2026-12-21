"""RFC 9457 errors for both application rules and framework failures."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as SQLTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from services import ServiceError

BASE = "https://example.com/problems/"
MEDIA = "application/problem+json"
log = logging.getLogger(__name__)

STATUSES = {
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "COURSE_NOT_FOUND": 404,
    "STUDENT_NOT_FOUND": 404,
    "ENROLLMENT_NOT_FOUND": 404,
    "LESSON_NOT_FOUND": 404,
    "VIDEO_NOT_FOUND": 404,
    "EMAIL_TAKEN": 409,
    "ALREADY_ENROLLED": 409,
    "COURSE_ID_TAKEN": 409,
    "COURSE_HAS_ENROLLMENTS": 409,
    "VIDEO_TOO_LARGE": 413,
    "UNSUPPORTED_VIDEO_TYPE": 415,
    "INVALID_RANGE": 416,
    "RATE_LIMITED": 429,
    "AI_UNAVAILABLE": 503,
    "AI_BAD_RESPONSE": 502,
}


def responses(*statuses: int) -> dict:
    """Describe actual problem responses in OpenAPI, including validation fields."""
    docs = {}
    for code in statuses:
        properties = {
            "type": {"type": "string"},
            "title": {"type": "string"},
            "status": {"type": "integer", "example": code},
            "detail": {"type": "string"},
            "instance": {"type": "string"},
        }
        if code == 422:
            properties["errors"] = {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string"},
                        "message": {"type": "string"},
                    },
                },
            }
        docs[code] = {
            "description": HTTPStatus(code).phrase,
            "content": {
                MEDIA: {"schema": {"type": "object", "properties": properties}}
            },
        }
    return docs


def problem(
    request: Request,
    status: int,
    detail: str,
    *,
    code: str | None = None,
    headers: dict | None = None,
    **extra,
) -> JSONResponse:
    title = HTTPStatus(status).phrase
    slug = (code or title).lower().replace("_", "-").replace(" ", "-")
    if status in (401, 403, 429):
        actor = getattr(request.state, "actor", "guest")
        log.warning("Request refused status=%d actor=%s", status, actor)
    if status == 401:
        headers = {"WWW-Authenticate": "Bearer", **(headers or {})}
    return JSONResponse(
        {
            "type": BASE + slug,
            "title": title,
            "detail": detail,
            "status": status,
            "instance": request.url.path,
            **extra,
        },
        status_code=status,
        headers=headers,
        media_type=MEDIA,
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def on_service_error(request: Request, exc: ServiceError):
        return problem(
            request, STATUSES[exc.code], exc.message, code=exc.code, headers=exc.headers
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        detail = (
            exc.detail if exc.status_code < 500 else HTTPStatus(exc.status_code).phrase
        )
        return problem(request, exc.status_code, detail, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(part) for part in err["loc"][1:]) or "body",
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        return problem(
            request,
            422,
            "Please check the highlighted fields.",
            code="VALIDATION_ERROR",
            errors=errors,
        )

    @app.middleware("http")
    async def handle_failures(request: Request, call_next):
        # Catch before ServerErrorMiddleware re-raises a traceback to Uvicorn.
        try:
            return await call_next(request)
        except (OperationalError, InterfaceError, SQLTimeout):
            log.error("Database unavailable")
            return problem(request, 503, "Database temporarily unavailable.")
        except Exception as exc:  # noqa: BLE001 - final HTTP error boundary
            log.error("Request failed (%s)", type(exc).__name__)
            return problem(request, 500, "Something went wrong. Please try again.")
