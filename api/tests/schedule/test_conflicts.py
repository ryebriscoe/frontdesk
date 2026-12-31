from datetime import date

import pytest

from app.schedule.calendar import Busy, Court
from app.schedule.conflicts import find_conflicts
from tests.schedule.courts import FULL, HALF_A, HALF_B, UNIT_A, UNIT_B, at, booked, calendar

TUESDAY = date(2027, 1, 12)
SIX_TO_EIGHT = at(TUESDAY, 18, 20)


@pytest.mark.parametrize(("asked", "taken"), [(FULL, HALF_A), (HALF_B, FULL), (HALF_A, HALF_A)])
def test_courts_that_share_a_half_block_each_other(asked: Court, taken: Court) -> None:
    gym = calendar(booked(taken, at(TUESDAY, 19, 21), "Youth league"))
    assert find_conflicts([SIX_TO_EIGHT], asked.id, gym) == ["Booked: Youth league"]


def test_the_other_half_is_not_a_conflict() -> None:
    gym = calendar(booked(HALF_A, SIX_TO_EIGHT))
    assert find_conflicts([SIX_TO_EIGHT], HALF_B.id, gym) == [None]


def test_back_to_back_is_not_a_conflict() -> None:
    gym = calendar(booked(FULL, at(TUESDAY, 16, 18)), booked(FULL, at(TUESDAY, 20, 22)))
    assert find_conflicts([SIX_TO_EIGHT], FULL.id, gym) == [None]


def test_closures_count_for_the_whole_gym_or_one_half() -> None:
    whole = Busy(frozenset({UNIT_A, UNIT_B}), at(TUESDAY, 8, 22), "Closed: Holiday")
    half = Busy(frozenset({UNIT_B}), at(TUESDAY, 8, 22), "Closed: Floor repair")
    assert find_conflicts([SIX_TO_EIGHT], HALF_A.id, calendar(whole)) == ["Closed: Holiday"]
    assert find_conflicts([SIX_TO_EIGHT], HALF_A.id, calendar(half)) == [None]
    assert find_conflicts([SIX_TO_EIGHT], FULL.id, calendar(half)) == ["Closed: Floor repair"]


@pytest.mark.parametrize(
    ("hours", "is_open"),
    [
        (((480, 1320),), True),
        (((1080, 1200),), True),  # exactly 6 to 8pm
        (((480, 1140),), False),  # closes at 7pm
        (((1110, 1320),), False),  # opens at 6:30pm
        (((480, 1140), (1140, 1320)), True),  # two rows that touch
        (((480, 1100), (1140, 1320)), False),  # a gap in the middle
        ((), False),  # closed that day
    ],
)
def test_opening_hours(hours: tuple[tuple[int, int], ...], is_open: bool) -> None:
    found = find_conflicts([SIX_TO_EIGHT], FULL.id, calendar(hours=hours))
    assert found == [None if is_open else "The gym is not open then"]


def test_opening_hours_follow_local_time_after_march_14() -> None:
    gym = calendar(hours=((1080, 1200),))
    assert find_conflicts([at(date(2027, 3, 16), 18, 20)], FULL.id, gym) == [None]


def test_every_reason_is_listed_once() -> None:
    gym = calendar(
        booked(HALF_A, at(TUESDAY, 18, 19), "Clinic"),
        booked(HALF_B, at(TUESDAY, 18, 19), "Yoga"),
        booked(HALF_A, at(TUESDAY, 19, 20), "Clinic"),
    )
    assert find_conflicts([SIX_TO_EIGHT], FULL.id, gym) == ["Booked: Clinic. Booked: Yoga"]
