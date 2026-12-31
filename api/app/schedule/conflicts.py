"""Finds which sessions clash with bookings, closures, or opening hours (FR6, FR7)."""

from uuid import UUID

from app.schedule.calendar import Calendar
from app.schedule.sessions import Session


def find_conflicts(sessions: list[Session], court_id: UUID, calendar: Calendar) -> list[str | None]:
    """One entry per session, in order: the reason it clashes, or None if it is open."""
    return [calendar.why_not(court_id, session) for session in sessions]
