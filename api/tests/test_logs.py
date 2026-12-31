import io
import json
import logging
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.logs import JsonFormatter, configure_logging, mask, request_id_var


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("write to coach.jo@example.com today", "write to [email] today"),
        ("call 555-123-4567", "call [phone]"),
        ("call (555) 123-4567", "call [phone]"),
        ("call +1 555 123 4567", "call [phone]"),
        ("text 5551234567.", "text [phone]."),
        ("GET /api/accept/abc123XYZ_-token", "GET /api/accept/[token]"),
        ("GET /api/accept/abc123/changes", "GET /api/accept/[token]/changes"),
    ],
)
def test_mask_hides_contact_details_and_tokens(text: str, expected: str) -> None:
    assert mask(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "2027-01-12 to 2027-03-25",
        "22 sessions, 3 moved, total 277200 cents",
        "2026-12-21T22:00:00.123+00:00",
        "request 3f1c9a2b-0d4e-4c55-9a7b-1e2f3a4b5c6d",
    ],
)
def test_mask_leaves_dates_amounts_and_ids_alone(text: str) -> None:
    assert mask(text) == text


def _format(message: str, **extra: object) -> dict[str, object]:
    record = logging.LogRecord("test", logging.INFO, __file__, 1, message, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    result: dict[str, object] = json.loads(JsonFormatter().format(record))
    return result


def test_log_line_is_json_with_request_id_and_extras() -> None:
    token = request_id_var.set("req-12345678")
    try:
        entry = _format("quote built", sessions=22)
    finally:
        request_id_var.reset(token)

    assert entry["message"] == "quote built"
    assert entry["request_id"] == "req-12345678"
    assert entry["sessions"] == 22
    assert entry["level"] == "INFO"


def test_log_line_masks_contact_details_in_message_and_extras() -> None:
    entry = _format("from coach@example.com", note="phone 555-123-4567")

    assert "example.com" not in json.dumps(entry)
    assert "4567" not in json.dumps(entry)


def test_uvicorn_access_log_is_off() -> None:
    """Bug found in 1.2: uvicorn's access line logged visitor IP addresses."""
    configure_logging()

    assert logging.getLogger("uvicorn.access").disabled


def test_terminal_color_copy_of_message_is_dropped() -> None:
    """Bug found in 1.2: uvicorn's color_message put terminal codes in the logs."""
    entry = _format("Started server process", color_message="\x1b[36mStarted\x1b[0m")

    assert "color_message" not in entry


@pytest.fixture
def request_log() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("app.requests")
    logger.addHandler(handler)
    yield stream
    logger.removeHandler(handler)


def _lines(stream: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_request_id_is_kept_returned_and_logged(
    client: TestClient, request_log: io.StringIO
) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "web-abcdef12"})

    assert response.headers["X-Request-ID"] == "web-abcdef12"
    request_lines = [line for line in _lines(request_log) if line["message"] == "request"]
    assert request_lines[-1]["request_id"] == "web-abcdef12"
    assert request_lines[-1]["path"] == "/api/health"
    assert request_lines[-1]["status"] == 200


def test_bad_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "has spaces and; stuff"})

    assert response.headers["X-Request-ID"] != "has spaces and; stuff"
    assert len(response.headers["X-Request-ID"]) == 32


def test_unhandled_error_returns_the_error_shape(
    client: TestClient, request_log: io.StringIO
) -> None:
    app = client.app
    assert isinstance(app, FastAPI)

    @app.get("/api/test-boom")
    def boom() -> None:
        raise RuntimeError("boom for coach@example.com")

    try:
        response = client.get("/api/test-boom")
    finally:
        app.router.routes.pop()

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "X-Request-ID" in response.headers
    assert "example.com" not in request_log.getvalue()
