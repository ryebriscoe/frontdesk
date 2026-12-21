import pytest
from fastapi.testclient import TestClient

from app.db import describe_target
from app.routes.health import HealthCache


def test_health_ok_when_database_reachable(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


@pytest.mark.usefixtures("unreachable_database")
def test_health_fails_when_database_unreachable(client: TestClient) -> None:
    """Required test: a deploy's health check must fail if the database is down."""
    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class CountingCheck:
    """Stands in for the database check, and counts how often it runs."""

    def __init__(self, result: bool) -> None:
        self.result = result
        self.calls = 0

    def __call__(self) -> bool:
        self.calls += 1
        return self.result


def test_cache_reuses_answer_for_30_seconds() -> None:
    check = CountingCheck(result=True)
    clock = FakeClock()
    cache = HealthCache(check, seconds=30, clock=clock)

    assert cache.database_ok()
    clock.now += 29.9
    assert cache.database_ok()
    assert check.calls == 1

    clock.now += 0.1
    assert cache.database_ok()
    assert check.calls == 2


def test_cache_remembers_failures_too() -> None:
    """Otherwise a flood of calls during an outage would retry the database each time."""
    check = CountingCheck(result=False)
    clock = FakeClock()
    cache = HealthCache(check, seconds=30, clock=clock)

    assert not cache.database_ok()
    assert not cache.database_ok()
    assert check.calls == 1


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u:secret@ep-x-123.us-west-2.aws.neon.tech/neondb", "neon"),
        ("postgresql://u:secret@localhost:5432/frontdesk", "local"),
        ("postgresql://u:secret@db:5432/frontdesk", "local"),
        ("postgresql://u:secret@example.com/x", "other"),
    ],
)
def test_describe_target_never_shows_password(url: str, expected: str) -> None:
    assert describe_target(url) == expected
