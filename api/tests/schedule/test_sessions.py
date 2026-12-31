from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.schedule.sessions import Season, SeasonProblem, build_sessions

LA = ZoneInfo("America/Los_Angeles")
DEC_22 = datetime(2026, 12, 22, 18, tzinfo=UTC)  # tests never use the real "today"
TUE, THU = 1, 3

SAMPLE = Season(
    weekdays=frozenset({TUE, THU}),
    start_minute=18 * 60,
    end_minute=20 * 60,
    first_day=date(2027, 1, 12),
    last_day=date(2027, 3, 25),
)


def season(**changes: object) -> Season:
    return Season(**{**vars(SAMPLE), **changes})


def test_the_sample_gives_22_sessions() -> None:
    sessions = build_sessions(SAMPLE, LA, now=DEC_22)

    assert len(sessions) == 22
    assert sessions[0].start.astimezone(LA) == datetime(2027, 1, 12, 18, tzinfo=LA)
    assert sessions[-1].end.astimezone(LA) == datetime(2027, 3, 25, 20, tzinfo=LA)


def test_every_session_starts_at_6pm_local_before_and_after_march_14() -> None:
    sessions = build_sessions(SAMPLE, LA, now=DEC_22)

    assert {s.start.astimezone(LA).hour for s in sessions} == {18}
    before = [s.start.hour for s in sessions if s.start < datetime(2027, 3, 14, tzinfo=UTC)]
    after = [s.start.hour for s in sessions if s.start > datetime(2027, 3, 14, tzinfo=UTC)]
    assert (set(before), set(after)) == ({2}, {1})  # UTC moves so that local time does not
    assert len(after) == 4


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"end_minute": 17 * 60}, "end_before_start"),
        ({"end_minute": 18 * 60}, "end_before_start"),
        ({"start_minute": 23 * 60, "end_minute": 25 * 60}, "crosses_midnight"),
        ({"last_day": date(2027, 1, 11)}, "last_day_before_first"),
        ({"first_day": date(2026, 12, 1)}, "in_the_past"),
        ({"weekdays": frozenset()}, "no_sessions"),
        ({"last_day": date(2027, 1, 12), "weekdays": frozenset({6})}, "no_sessions"),
        ({"last_day": date(9999, 12, 31)}, "too_many_sessions"),
        (
            {"first_day": date(2027, 3, 14), "last_day": date(2027, 3, 14),
             "weekdays": frozenset({6}), "start_minute": 150, "end_minute": 240},
            "time_does_not_exist",
        ),
    ],
)  # fmt: skip
def test_bad_requests_are_refused(changes: dict[str, object], code: str) -> None:
    with pytest.raises(SeasonProblem) as problem:
        build_sessions(season(**changes), LA, now=DEC_22)
    assert problem.value.code == code
    assert problem.value.message.endswith(".")


def test_a_session_that_already_started_today_is_in_the_past() -> None:
    today = season(first_day=date(2027, 1, 12), last_day=date(2027, 1, 12))
    just_before = datetime(2027, 1, 12, 17, 59, tzinfo=LA)
    assert len(build_sessions(today, LA, now=just_before)) == 1
    with pytest.raises(SeasonProblem):
        build_sessions(today, LA, now=just_before + timedelta(minutes=2))


def test_exactly_120_sessions_is_allowed() -> None:
    daily = frozenset(range(7))
    first = date(2027, 5, 1)
    ok = season(weekdays=daily, first_day=first, last_day=first + timedelta(days=119))
    assert len(build_sessions(ok, LA, now=DEC_22)) == 120
    with pytest.raises(SeasonProblem) as problem:
        build_sessions(
            season(weekdays=daily, first_day=first, last_day=first + timedelta(days=120)),
            LA,
            now=DEC_22,
        )
    assert problem.value.code == "too_many_sessions"


@given(
    weekdays=st.frozensets(st.integers(0, 6), min_size=1),
    start=st.integers(4 * 60, 23 * 60),
    length=st.integers(1, 240),
    first=st.dates(date(2027, 1, 1), date(2029, 12, 31)),
    days=st.integers(0, 110),
    zone=st.sampled_from(["America/Los_Angeles", "America/New_York", "America/Phoenix", "UTC"]),
)
def test_sessions_never_overlap_and_keep_their_local_time(
    weekdays: frozenset[int], start: int, length: int, first: date, days: int, zone: str
) -> None:
    asked = Season(
        weekdays=weekdays,
        start_minute=start,
        end_minute=min(start + length, 1440),
        first_day=first,
        last_day=first + timedelta(days=days),
    )
    tz = ZoneInfo(zone)
    try:
        sessions = build_sessions(asked, tz, now=DEC_22)
    except SeasonProblem as problem:
        assert problem.code == "no_sessions"
        return
    for earlier, later in zip(sessions, sessions[1:], strict=False):
        assert earlier.end <= later.start
    for session in sessions:
        local = session.start.astimezone(tz)
        assert local.hour * 60 + local.minute == start
        assert local.weekday() in weekdays
        assert asked.first_day <= local.date() <= asked.last_day
