from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.settings import get_settings
from app.template import load_template


@pytest.fixture
def demo_on(monkeypatch: pytest.MonkeyPatch, setup_conn: psycopg.Connection) -> Iterator[None]:
    load_template(setup_conn)
    monkeypatch.setenv("PUBLIC_DEMO", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.usefixtures("demo_on")
def test_load_a_file_then_read_the_result(client: TestClient) -> None:
    sent = client.post(
        "/api/imports?kind=customers&file_name=old.csv",
        content="name,email,phone\nA,a@example.com,\nB,b[at]example.com,\n",
        headers={"Content-Type": "text/csv"},
    )
    assert sent.status_code == 201
    body = sent.json()
    assert (body["rows_total"], body["rows_added"], body["rows_rejected"]) == (2, 1, 1)
    assert body["issues"][0]["row_number"] == 3
    assert client.get(f"/api/imports/{body['id']}").json() == body


@pytest.mark.usefixtures("demo_on")
def test_load_the_bundled_sample(client: TestClient) -> None:
    sent = client.post("/api/imports?kind=bookings&sample=true")
    assert sent.status_code == 201
    assert sent.json()["file_name"] == "messy_bookings.csv"


@pytest.mark.usefixtures("demo_on")
@pytest.mark.parametrize(
    ("query", "body", "status"),
    [
        ("kind=customers&file_name=a.csv", b"name,email\n", 422),
        ("kind=customers&file_name=a.csv", b"x" * 1_000_001, 413),
        ("kind=secrets&file_name=a.csv", b"x", 422),
    ],
)
def test_problems_use_the_one_error_shape(
    client: TestClient, query: str, body: bytes, status: int
) -> None:
    response = client.post(f"/api/imports?{query}", content=body)
    assert response.status_code == status
    assert set(response.json()["error"]) == {"code", "message", "next"}


@pytest.mark.usefixtures("demo_on")
def test_an_unknown_import_is_not_found(client: TestClient) -> None:
    response = client.get("/api/imports/00000000-0000-0000-0000-000000000009")
    assert response.status_code == 404


def test_everything_but_health_is_closed_while_the_demo_is_off(client: TestClient) -> None:
    """The live API answers only /api/health until 1.13 (DESIGN 17)."""
    closed = client.post("/api/imports?kind=bookings&sample=true")
    missing = client.get("/api/no-such-page")
    assert closed.status_code == missing.status_code == 404
    assert closed.json() == missing.json()
    assert client.get("/api/health").status_code == 200
