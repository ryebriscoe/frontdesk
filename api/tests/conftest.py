"""Point the app at the local test database before anything imports it."""

import os
from collections.abc import Iterator

import psycopg
import pytest

from tests.db_guard import UnsafeTestDatabase, as_user, check_test_database_url

try:
    TEST_DATABASE_URL = check_test_database_url(os.environ.get("TEST_DATABASE_URL"))
except UnsafeTestDatabase as problem:
    pytest.exit(f"Refusing to run tests: {problem}", returncode=2)

# Docker only listens on 127.0.0.1. On Windows, "localhost" tries IPv6 first and waits
# about 2 seconds on every connection.
TEST_DATABASE_URL = TEST_DATABASE_URL.replace("@localhost:", "@127.0.0.1:")

# The app reads DATABASE_URL. In tests it must be the test database, whatever .env says.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SETUP_DATABASE_URL"] = as_user(TEST_DATABASE_URL, "frontdesk_setup")
os.environ["MIGRATION_DATABASE_URL"] = as_user(TEST_DATABASE_URL, "frontdesk_owner")
# Closed, like the live API. Docker Compose turns the demo on, so say it here.
os.environ["PUBLIC_DEMO"] = "false"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import close_pool  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.health import health_cache  # noqa: E402
from app.settings import get_settings  # noqa: E402

ALEMBIC = Config("alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def fresh_tables() -> None:
    """Start every test run from nothing, then run the real migrations."""
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"], autocommit=True) as conn:
        tables = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        for (name,) in tables.fetchall():
            conn.execute(
                psycopg.sql.SQL("DROP TABLE {} CASCADE").format(psycopg.sql.Identifier(name))
            )
    command.upgrade(ALEMBIC, "head")


@pytest.fixture
def setup_conn() -> Iterator[psycopg.Connection]:
    """A connection that can see every gym. Deletes all gyms before and after the test."""
    with psycopg.connect(os.environ["SETUP_DATABASE_URL"], autocommit=True) as conn:
        conn.execute("DELETE FROM venues")
        yield conn
        conn.execute("DELETE FROM venues")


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
