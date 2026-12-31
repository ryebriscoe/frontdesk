"""What a gym has open and what is already taken, read once so the rules need no database."""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.range import TimestamptzRange

from app.schedule.localtime import MINUTES_IN_DAY
from app.schedule.sessions import Session


@dataclass(frozen=True)
class Court:
    """Something people rent. Full court uses both halves, so it has two units."""

    id: UUID
    name: str
    size: str
    units: frozenset[UUID]


@dataclass(frozen=True)
class Busy:
    """Time that is taken by a booking or a closure, and why."""

    units: frozenset[UUID]
    time: Session
    reason: str


@dataclass(frozen=True)
class Calendar:
    zone: ZoneInfo
    courts: dict[UUID, Court]  # active courts only
    busy: list[Busy]
    hours: dict[int, list[tuple[int, int]]]  # by weekday, in local minutes, in order

    def why_not(self, court_id: UUID, session: Session) -> str | None:
        """Why this court cannot be used then, or None if it is free."""
        if not self._is_open(session):
            return "The gym is not open then"
        units = self.courts[court_id].units
        reasons = [
            busy.reason for busy in self.busy if busy.units & units and busy.time.overlaps(session)
        ]
        return ". ".join(dict.fromkeys(reasons)) or None

    def _is_open(self, session: Session) -> bool:
        start = session.start.astimezone(self.zone)
        end = session.end.astimezone(self.zone)
        needed = start.hour * 60 + start.minute
        until = end.hour * 60 + end.minute + (end.date() - start.date()).days * MINUTES_IN_DAY
        # Rows that touch, such as 8 to 12 and 12 to 10, count as one.
        for opens, closes in self.hours.get(start.weekday(), []):
            if opens <= needed < closes:
                needed = closes
        return needed >= until


def load_calendar(conn: psycopg.Connection, sessions: list[Session]) -> Calendar:
    """Read one gym's calendar around these sessions. Row security picks the gym."""
    # A swap can move a session within its week, so read a week more on each side.
    window = TimestamptzRange(
        sessions[0].start - timedelta(days=7), sessions[-1].end + timedelta(days=7)
    )
    zone = conn.execute("SELECT time_zone FROM venues").fetchone()
    assert zone is not None
    courts = {
        id_: Court(id_, name, size, frozenset(units))
        for id_, name, size, units in conn.execute(
            "SELECT s.id, s.name, s.court_size, array_agg(su.unit_id) FROM spaces s "
            "JOIN space_units su ON su.space_id = s.id WHERE s.is_active GROUP BY s.id"
        )
    }
    every_unit = frozenset(id_ for (id_,) in conn.execute("SELECT id FROM units"))

    busy = [
        Busy(frozenset({unit}), Session(during.lower, during.upper), f"Booked: {label}")
        for unit, during, label in conn.execute(
            "SELECT ru.unit_id, ru.during, r.label FROM reservation_units ru "
            "JOIN reservations r ON r.id = ru.reservation_id "
            "WHERE ru.active AND ru.during && %s ORDER BY lower(ru.during), r.label",
            (window,),
        )
    ]
    busy += [
        Busy(
            frozenset({unit}) if unit else every_unit,
            Session(during.lower, during.upper),
            f"Closed: {reason}",
        )
        for unit, during, reason in conn.execute(
            "SELECT unit_id, during, reason FROM closures WHERE during && %s ORDER BY during",
            (window,),
        )
    ]
    hours: dict[int, list[tuple[int, int]]] = {}
    for weekday, start, end in conn.execute(
        "SELECT weekday, start_minute, end_minute FROM opening_hours ORDER BY 1, 2"
    ):
        hours.setdefault(weekday, []).append((start, end))
    return Calendar(ZoneInfo(zone[0]), courts, busy, hours)
