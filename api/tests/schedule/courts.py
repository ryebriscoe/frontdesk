"""A small made-up gym in memory, for schedule tests that need no database."""

from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from app.schedule.calendar import Busy, Calendar, Court
from app.schedule.localtime import to_utc
from app.schedule.sessions import Session

LA = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 22, 18, tzinfo=UTC)
UNIT_A, UNIT_B = UUID(int=1), UUID(int=2)
FULL = Court(UUID(int=10), "Full court", "full", frozenset({UNIT_A, UNIT_B}))
HALF_A = Court(UUID(int=11), "Half court A", "half", frozenset({UNIT_A}))
HALF_B = Court(UUID(int=12), "Half court B", "half", frozenset({UNIT_B}))


def at(day: date, start_hour: float, end_hour: float) -> Session:
    return Session(to_utc(day, round(start_hour * 60), LA), to_utc(day, round(end_hour * 60), LA))


def booked(court: Court, session: Session, label: str = "League") -> Busy:
    return Busy(court.units, session, f"Booked: {label}")


def calendar(*busy: Busy, hours: tuple[tuple[int, int], ...] = ((480, 1320),)) -> Calendar:
    return Calendar(
        zone=LA,
        courts={court.id: court for court in (FULL, HALF_A, HALF_B)},
        busy=list(busy),
        hours=dict.fromkeys(range(7), list(hours)),
    )
