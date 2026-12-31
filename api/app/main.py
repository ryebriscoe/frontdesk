"""The FastAPI app. Every route lives under /api, locally and on AWS."""

import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import close_pool
from app.logs import configure_logging, request_id_var
from app.routes import health
from app.settings import get_settings

log = logging.getLogger("app.requests")

REQUEST_ID_HEADER = "X-Request-ID"
# A request ID from the browser is kept only if it looks like one, so a caller
# cannot put arbitrary text into the logs.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def error_body(code: str, message: str, next_step: str) -> dict[str, dict[str, str]]:
    """The one error shape (DESIGN 11): a code, a plain message, and what to do next."""
    return {"error": {"code": code, "message": message, "next": next_step}}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    close_pool()


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(title="FrontDesk API", lifespan=lifespan, docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
        allow_credentials=True,
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                log.exception("unhandled error")
                response = JSONResponse(
                    error_body(
                        "internal_error",
                        "Something went wrong on our side.",
                        "Try again in a moment.",
                    ),
                    status_code=500,
                )
            response.headers[REQUEST_ID_HEADER] = request_id
            log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            return response
        finally:
            request_id_var.reset(token)

    app.include_router(health.router, prefix="/api")
    return app


app = create_app()
