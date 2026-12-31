"""The database connection pool.

The pool keeps no idle connections (`min_size=0`) and closes unused ones after
a minute. An open connection keeps Neon's compute awake and uses up free hours.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlsplit
from uuid import UUID

from psycopg import Connection
from psycopg_pool import ConnectionPool

from app.settings import get_settings

log = logging.getLogger(__name__)

_pool: ConnectionPool | None = None


def describe_target(url: str) -> str:
    """Name the database a URL points to without revealing the password."""
    host = urlsplit(url).hostname or "unknown"
    if host.endswith(".neon.tech"):
        return "neon"
    if host in {"localhost", "127.0.0.1", "db"}:
        return "local"
    return "other"


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        url = get_settings().database_url
        _pool = ConnectionPool(
            url,
            min_size=0,
            max_size=4,
            max_idle=60,
            timeout=3,
            kwargs={"connect_timeout": 3},
            check=ConnectionPool.check_connection,
            open=True,
        )
        log.info("database pool ready", extra={"database": describe_target(url)})
    return _pool


@contextmanager
def venue_transaction(venue_id: UUID, conn: Connection | None = None) -> Iterator[Connection]:
    """One transaction that can only see and change one gym (BACKEND-SCHEMA 4).

    The gym is set for this transaction only, so it cannot leak to the next
    visitor who gets the same pooled connection.
    """
    if conn is None:
        with get_pool().connection() as pooled, venue_transaction(venue_id, pooled):
            yield pooled
        return
    with conn.transaction():
        conn.execute("SELECT set_config('app.venue_id', %s, true)", (str(venue_id),))
        yield conn


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
