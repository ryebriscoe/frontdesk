"""The one error shape (DESIGN 11): a code, a plain message, and what to do next."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AppError(Exception):
    """A problem the person using the app should be told about."""

    def __init__(self, status: int, code: str, message: str, next_step: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.next_step = next_step


def error_body(code: str, message: str, next_step: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message, "next": next_step}}


def server_error() -> AppError:
    return AppError(
        500, "internal_error", "Something went wrong on our side.", "Try again in a moment."
    )


def not_found() -> AppError:
    """Also used for "not allowed", so nobody learns that a page exists (APP-FLOW 3)."""
    return AppError(404, "not_found", "We could not find that page.", "Go back and try again.")


def _respond(error: AppError) -> JSONResponse:
    return JSONResponse(
        error_body(error.code, error.message, error.next_step), status_code=error.status
    )


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, error: AppError) -> JSONResponse:
        return _respond(error)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        if error.status_code == 404:
            return _respond(not_found())
        return _respond(
            AppError(error.status_code, "bad_request", "That did not work.", "Go back.")
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, __: RequestValidationError) -> JSONResponse:
        # The original error repeats what was sent, which may be private.
        return _respond(
            AppError(
                422,
                "invalid_request",
                "Something in that request is missing or wrong.",
                "Check it and try again.",
            )
        )
