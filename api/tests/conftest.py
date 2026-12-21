"""Point the app at the local test database before anything imports it."""

import os
from collections.abc import Iterator

import pytest

from tests.db_guard import UnsafeTestDatabase, check_test_database_url

try:
    TEST_DATABASE_URL = check_test_database_url(os.environ.get("TEST_DATABASE_URL"))
except UnsafeTestDatabase as problem:
    pytest.exit(f"Refusing to run tests: {problem}", returncode=2)

# The app reads DATABASE_URL. In tests it must be the test database, whatever .env says.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from fastapi.testclient import TestClient  # noqa: E402

from app.db import close_pool  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.health import health_cache  # noqa: E402
from app.settings import get_settings  # noqa: E402


@pytest.fixture
def client() -> Iterator[TestClient]:
    health_cache.reset()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    health_cache.reset()


@pytest.fixture
def unreachable_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Point the app at a port where no database is listening."""
    close_pool()
    get_settings.cache_clear()
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody:nothing@127.0.0.1:1/nothing_test")
    yield
    close_pool()
    get_settings.cache_clear()
