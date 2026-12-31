"""Tests may only ever touch the local test database (AGENTS.md, Databases)."""

from urllib.parse import urlsplit, urlunsplit

LOCAL_HOSTS = {"localhost", "127.0.0.1", "db"}


class UnsafeTestDatabase(Exception):
    pass


def check_test_database_url(url: str | None) -> str:
    """Return the URL if it is a local test database, otherwise refuse."""
    if not url:
        raise UnsafeTestDatabase("TEST_DATABASE_URL is not set.")
    parts = urlsplit(url)
    host = parts.hostname or ""
    name = parts.path.lstrip("/")
    if host not in LOCAL_HOSTS:
        raise UnsafeTestDatabase(f"Tests only run against a local database, not host {host!r}.")
    if not name.endswith("_test"):
        raise UnsafeTestDatabase(f"Test database names end in _test, not {name!r}.")
    return url


def as_user(url: str, user: str) -> str:
    """The same local test database as another user. All three share one local password."""
    parts = urlsplit(check_test_database_url(url))
    return urlunsplit(
        parts._replace(netloc=f"{user}:{parts.password}@{parts.netloc.split('@')[-1]}")
    )
