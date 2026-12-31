"""Turns "Tuesdays and Thursdays, 6 to 8pm, January 12 to March 25" into exact sessions (FR5)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.schedule.localtime import MINUTES_IN_DAY, TimeDoesNotExist, to_utc

MAX_SESSIONS = 120


@dataclass(frozen=True)
class Season:
    """What was asked for, in the gym's local time. 0 is Monday, and 6pm is minute 1080."""

    weekdays: frozenset[int]
    start_minute: int
    end_minute: int
    first_day: date
    last_day: date


@dataclass(frozen=True, order=True)
class Session:
    """One rental in UTC. The start is included and the end is not."""

    start: datetime
    end: datetime

    def overlaps(self, other: "Session") -> bool:
        return self.start < other.end and other.start < self.end


class SeasonProblem(Exception):
    """Why a season cannot be built, in words for the owner."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(code)
        self.code = code
        self.message = message


def build_sessions(season: Season, zone: ZoneInfo, now: datetime) -> list[Session]:
    """Every session, in order. `now` is passed in, so the same input gives the same answer."""
    if season.end_minute <= season.start_minute:
        raise SeasonProblem("end_before_start", "The end time is not after the start time.")
    if season.end_minute > MINUTES_IN_DAY:
        raise SeasonProblem("crosses_midnight", "A session cannot run past midnight.")
    if season.last_day < season.first_day:
        raise SeasonProblem("last_day_before_first", "The last day is before the first day.")

    sessions: list[Session] = []
    # Checking the count as it grows means a season ending in the year 9999 stops early.
    for offset in range((season.last_day - season.first_day).days + 1):
        day = season.first_day + timedelta(days=offset)
        if day.weekday() not in season.weekdays:
            continue
        if len(sessions) == MAX_SESSIONS:
            raise SeasonProblem(
                "too_many_sessions", f"One request can have up to {MAX_SESSIONS} sessions."
            )
        try:
            start = to_utc(day, season.start_minute, zone)
            end = to_utc(day, season.end_minute, zone)
        except TimeDoesNotExist:
            raise SeasonProblem(
                "time_does_not_exist", f"The clocks skip that time on {day:%B} {day.day}."
            ) from None
        if start < now:
            raise SeasonProblem("in_the_past", f"{day:%B} {day.day}, {day.year} is in the past.")
        sessions.append(Session(start, end))

    if not sessions:
        raise SeasonProblem("no_sessions", "None of those weekdays fall between those dates.")
    return sessions
