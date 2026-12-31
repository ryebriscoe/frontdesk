from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.schedule.localtime import TimeDoesNotExist, minutes_of, to_utc

LA = ZoneInfo("America/Los_Angeles")


def test_the_same_local_time_moves_an_hour_in_utc_after_march_14() -> None:
    assert to_utc(date(2027, 3, 11), 18 * 60, LA) == datetime(2027, 3, 12, 2, tzinfo=UTC)
    assert to_utc(date(2027, 3, 16), 18 * 60, LA) == datetime(2027, 3, 17, 1, tzinfo=UTC)


def test_1440_is_midnight_at_the_end_of_the_day() -> None:
    assert to_utc(date(2027, 1, 12), 1440, LA) == to_utc(date(2027, 1, 13), 0, LA)


def test_a_time_skipped_by_the_clock_change_is_refused() -> None:
    with pytest.raises(TimeDoesNotExist):
        to_utc(date(2027, 3, 14), 2 * 60 + 30, LA)


@pytest.mark.parametrize(("text", "minutes"), [("00:00", 0), ("18:00", 1080), ("24:00", 1440)])
def test_minutes_of(text: str, minutes: int) -> None:
    assert minutes_of(text) == minutes
