"""GET /api/health: is the API up, and can it reach the database?

Every deploy calls this, and a failure rolls the API back (DESIGN 16).
The answer is reused for 30 seconds, so repeated calls cannot keep the
database awake (DESIGN 17).
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db import get_pool

log = logging.getLogger(__name__)

router = APIRouter()

CACHE_SECONDS = 30.0


def ping_database() -> bool:
    try:
        with get_pool().connection() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        log.exception("database check failed")
        return False


@dataclass
class _Cached:
    ok: bool
    checked_at: float


class HealthCache:
    """Remembers the last database check, failed or not, for a set time."""

    def __init__(
        self,
        check: Callable[[], bool],
        seconds: float = CACHE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._check = check
        self._seconds = seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._last: _Cached | None = None

    def database_ok(self) -> bool:
        with self._lock:
            now = self._clock()
            if self._last is None or now - self._last.checked_at >= self._seconds:
                self._last = _Cached(ok=self._check(), checked_at=now)
            return self._last.ok

    def reset(self) -> None:
        with self._lock:
            self._last = None


health_cache = HealthCache(lambda: ping_database())


@router.get("/health")
def health() -> JSONResponse:
    if health_cache.database_ok():
        return JSONResponse({"status": "ok", "database": "ok"})
    return JSONResponse({"status": "error", "database": "unreachable"}, status_code=503)
