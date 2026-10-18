import logging
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analytics,
    assessments,
    auth,
    dashboard,
    exam_tools,
    exams,
    intelligence,
    learning,
    mistakes,
    ml,
    notes,
    planning,
    streak,
    students,
    syllabus,
    system,
    vision,
)
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, request_id_var
from app.providers.registry import get_providers

logger = logging.getLogger("app.request")


# Share-link tokens are secrets (only their hash is stored), so they never go into the logs.
_SHARED_TOKEN = re.compile(r"^(/shared/)[^/]+")


def _loggable_path(path: str) -> str:
    return _SHARED_TOKEN.sub(r"\1<token>", path)


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_providers()  # Resolve providers at startup so fallbacks are logged immediately.
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="PrepPilot API",
        version="0.1.0",
        description="Adaptive, personalized exam preparation. See SPEC.md in the repository.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.monotonic()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": _loggable_path(request.url.path),
                "status": response.status_code,
                "duration_ms": int((time.monotonic() - started) * 1000),
            },
        )
        return response

    register_error_handlers(app)
    app.include_router(system.router)
    for module in (
        auth,
        students,
        syllabus,
        exams,
        assessments,
        mistakes,
        planning,
        dashboard,
        analytics,
        intelligence,
        learning,
        exam_tools,
        ml,
        notes,
        vision,
        streak,
    ):
        app.include_router(module.router)
    return app


app = create_app()
