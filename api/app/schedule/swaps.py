"""Suggests another time for each session that clashes (FR8, DESIGN 8).

The order: the same time on another court of the same size, then the closest time
that day within 90 minutes, then the same time on the closest day that week.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from app.schedule.calendar import Calendar
from app.schedule.localtime import MINUTES_IN_DAY, TimeDoesNotExist, to_utc
from app.schedule.sessions import Session

STEP_MINUTES = 30
FURTHEST_MINUTES = 90


@dataclass(frozen=True)
class Offer:
    """The court and time offered for one session."""

    court_id: UUID
    session: Session


def suggest_swaps(
    sessions: list[Session],
    court_id: UUID,
    conflicts: list[str | None],
    calendar: Calendar,
    now: datetime,
) -> list[Offer | None]:
    """One entry per session, in order. None means no open time that week."""
    offers = [
        Offer(court_id, session) if reason is None else None
        for session, reason in zip(sessions, conflicts, strict=True)
    ]
    # Sessions already in the quote, and each swap as it is chosen, are off limits.
    taken = [offer.session for offer in offers if offer]
    for index, session in enumerate(sessions):
        if offers[index] is not None:
            continue
        for offer in _choices(session, court_id, calendar):
            if (
                offer.session.start >= now
                and not any(offer.session.overlaps(other) for other in taken)
                and calendar.why_not(offer.court_id, offer.session) is None
            ):
                offers[index] = offer
                taken.append(offer.session)
                break
    return offers


def _choices(session: Session, court_id: UUID, calendar: Calendar) -> Iterator[Offer]:
    """Every swap worth trying, best first."""
    asked = calendar.courts[court_id]
    others = sorted(
        (c for c in calendar.courts.values() if c.size == asked.size and c.id != court_id),
        key=lambda court: court.name,
    )
    for court in others:
        yield Offer(court.id, session)

    courts = [asked, *others]
    for minutes in range(STEP_MINUTES, FURTHEST_MINUTES + 1, STEP_MINUTES):
        for shift in (-minutes, minutes):  # the earlier one wins a tie
            if moved := _move(session, calendar, minutes=shift):
                yield from (Offer(court.id, moved) for court in courts)

    weekday = session.start.astimezone(calendar.zone).weekday()
    same_week = (day - weekday for day in range(7) if day != weekday)
    for days in sorted(same_week, key=lambda days: (abs(days), days)):
        if moved := _move(session, calendar, days=days):
            yield from (Offer(court.id, moved) for court in courts)


def _move(
    session: Session, calendar: Calendar, *, days: int = 0, minutes: int = 0
) -> Session | None:
    """Move by the local clock, so 6pm stays 6pm when the clocks change."""
    start = session.start.astimezone(calendar.zone)
    end = session.end.astimezone(calendar.zone)
    first = start.hour * 60 + start.minute + minutes
    last = end.hour * 60 + end.minute + (end.date() - start.date()).days * MINUTES_IN_DAY + minutes
    if first < 0 or last > MINUTES_IN_DAY:
        return None  # it would leave the day
    day = start.date() + timedelta(days=days)
    try:
        return Session(to_utc(day, first, calendar.zone), to_utc(day, last, calendar.zone))
    except TimeDoesNotExist:
        return None
