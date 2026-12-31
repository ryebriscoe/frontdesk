from dataclasses import replace
from datetime import date, datetime, timedelta
from uuid import UUID

from hypothesis import given
from hypothesis import strategies as st

from app.schedule.calendar import Busy, Calendar, Court
from app.schedule.conflicts import find_conflicts
from app.schedule.sessions import Session
from app.schedule.swaps import Offer, suggest_swaps
from tests.schedule.courts import (
    FULL,
    HALF_A,
    HALF_B,
    NOW,
    UNIT_A,
    UNIT_B,
    at,
    booked,
    calendar,
)  # fmt: skip

MON, TUE, WED, THU, FRI = (date(2027, 1, day) for day in range(11, 16))
SIX_TO_EIGHT = at(TUE, 18, 20)


def swap_one(
    gym: Calendar, court: Court = FULL, session: Session = SIX_TO_EIGHT, now: datetime = NOW
) -> Offer | None:
    conflicts = find_conflicts([session], court.id, gym)
    assert conflicts != [None], "the test needs a conflict"
    return suggest_swaps([session], court.id, conflicts, gym, now)[0]


def test_an_open_session_is_offered_as_asked() -> None:
    offers = suggest_swaps([SIX_TO_EIGHT], FULL.id, [None], calendar(), NOW)
    assert offers == [Offer(FULL.id, SIX_TO_EIGHT)]


def test_first_choice_is_the_same_time_on_another_court_of_the_same_size() -> None:
    gym = calendar(booked(HALF_A, SIX_TO_EIGHT))
    assert swap_one(gym, HALF_A) == Offer(HALF_B.id, SIX_TO_EIGHT)


def test_a_full_court_is_never_swapped_for_a_half() -> None:
    gym = calendar(booked(HALF_A, at(TUE, 8, 22)))
    offer = swap_one(gym)
    assert offer is not None and offer.court_id == FULL.id


def test_second_choice_is_the_closest_time_that_day() -> None:
    gym = calendar(booked(FULL, at(TUE, 18, 18.5)))
    assert swap_one(gym) == Offer(FULL.id, at(TUE, 18.5, 20.5))


def test_the_earlier_time_wins_a_tie() -> None:
    gym = calendar(booked(FULL, at(TUE, 18.5, 19.5)))
    assert swap_one(gym) == Offer(FULL.id, at(TUE, 16.5, 18.5))


def test_90_minutes_is_the_furthest_it_moves_that_day() -> None:
    until_730 = calendar(booked(FULL, at(TUE, 17, 19.5)))
    until_8 = calendar(booked(FULL, at(TUE, 17, 20)))
    assert swap_one(until_730) == Offer(FULL.id, at(TUE, 19.5, 21.5))
    assert swap_one(until_8) == Offer(FULL.id, at(MON, 18, 20))


def test_third_choice_is_the_same_time_on_the_closest_day_that_week() -> None:
    all_tuesday = booked(FULL, at(TUE, 8, 22))
    monday = booked(HALF_A, at(MON, 18, 20))
    wednesday = booked(HALF_B, at(WED, 19, 20))
    assert swap_one(calendar(all_tuesday)) == Offer(FULL.id, at(MON, 18, 20))
    assert swap_one(calendar(all_tuesday, monday)) == Offer(FULL.id, at(WED, 18, 20))
    assert swap_one(calendar(all_tuesday, monday, wednesday)) == Offer(FULL.id, at(THU, 18, 20))


def test_it_never_leaves_the_week() -> None:
    """The week is Monday to Sunday, so next Monday does not count."""
    whole_week = [booked(FULL, at(MON + timedelta(days=d), 8, 22)) for d in range(7)]
    assert swap_one(calendar(*whole_week)) is None


def test_it_never_offers_a_time_in_the_past() -> None:
    gym = calendar(booked(FULL, at(TUE, 8, 22)))
    tuesday_noon = at(TUE, 12, 13).start
    assert swap_one(gym, now=tuesday_noon) == Offer(FULL.id, at(WED, 18, 20))


def test_it_stays_inside_opening_hours() -> None:
    gym = calendar(booked(FULL, at(TUE, 18, 19)), hours=((1080, 1200),))
    assert swap_one(gym) == Offer(FULL.id, at(MON, 18, 20))


def test_a_swap_never_lands_on_another_session_in_the_quote() -> None:
    asked = [at(day, 18, 20) for day in (MON, TUE, WED)]
    gym = calendar(booked(FULL, at(TUE, 8, 22)))
    offers = suggest_swaps(asked, FULL.id, find_conflicts(asked, FULL.id, gym), gym, NOW)
    assert offers[1] == Offer(FULL.id, at(THU, 18, 20))


def test_two_swaps_never_take_the_same_time() -> None:
    asked = [at(TUE, 18, 20), at(WED, 18, 20)]
    gym = calendar(booked(FULL, at(TUE, 8, 22)), booked(FULL, at(WED, 8, 22)))
    offers = suggest_swaps(asked, FULL.id, find_conflicts(asked, FULL.id, gym), gym, NOW)
    assert offers == [Offer(FULL.id, at(MON, 18, 20)), Offer(FULL.id, at(THU, 18, 20))]


def test_the_local_time_is_kept_across_the_clock_change() -> None:
    """Saturday March 13 to Sunday March 14: still 6pm, though UTC moves an hour."""
    saturday = date(2027, 3, 13)
    week = [booked(FULL, at(date(2027, 3, 8) + timedelta(days=d), 8, 22)) for d in range(6)]
    offer = swap_one(calendar(*week), session=at(saturday, 18, 20))
    assert offer == Offer(FULL.id, at(date(2027, 3, 14), 18, 20))


busy_times = st.builds(
    lambda units, day, start, length: Busy(
        frozenset(units),
        at(MON + timedelta(days=day), start / 2, min(start + length, 48) / 2),
        "Booked: x",
    ),
    st.sets(st.sampled_from([UNIT_A, UNIT_B]), min_size=1),
    st.integers(0, 13),
    st.integers(14, 42),
    st.integers(1, 12),
)


@given(
    busy=st.lists(busy_times, max_size=25),
    days=st.sets(st.integers(0, 13), min_size=1),
    start=st.integers(16, 40),
    court=st.sampled_from([FULL, HALF_A, HALF_B]),
)
def test_offers_are_always_open_and_never_overlap(
    busy: list[Busy], days: set[int], start: int, court: Court
) -> None:
    gym = calendar(*busy)
    asked = [at(MON + timedelta(days=day), start / 2, start / 2 + 2) for day in sorted(days)]
    conflicts = find_conflicts(asked, court.id, gym)
    offers = suggest_swaps(asked, court.id, conflicts, gym, NOW)

    made = [offer for offer in offers if offer]
    for index, offer in enumerate(made):
        assert gym.why_not(offer.court_id, offer.session) is None
        assert gym.courts[offer.court_id].size == court.size
        assert not any(offer.session.overlaps(other.session) for other in made[index + 1 :])
    for session, conflict, result in zip(asked, conflicts, offers, strict=True):
        if conflict is None:
            assert result == Offer(court.id, session)


def test_an_inactive_court_is_never_offered() -> None:
    gym = calendar(booked(HALF_A, at(TUE, 8, 22)))
    without_b = replace(gym, courts={FULL.id: FULL, HALF_A.id: HALF_A})
    offer = swap_one(without_b, HALF_A)
    assert offer is not None and offer.court_id == UUID(int=11)
