"""Turns a gym's local dates and times into UTC, and back.

Times of day are minutes after midnight, the way the database stores them
(BACKEND-SCHEMA 1). 1440 is midnight at the end of the day.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MINUTES_IN_DAY = 1440


class TimeDoesNotExist(ValueError):
    """A local time the clocks skip in spring, such as 2:30am on March 14, 2027."""


def to_utc(day: date, minute: int, zone: ZoneInfo) -> datetime:
    days, minute = divmod(minute, MINUTES_IN_DAY)
    local = datetime.combine(
        day + timedelta(days=days), time(minute // 60, minute % 60), tzinfo=zone
    )
    moment = local.astimezone(UTC)
    if moment.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
        raise TimeDoesNotExist(f"{local:%Y-%m-%d %H:%M} does not exist in {zone.key}")
    return moment


def minutes_of(text: str) -> int:
    """Minutes after midnight for a 24-hour time such as 18:00."""
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)
