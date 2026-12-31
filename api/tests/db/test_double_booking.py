"""The database itself refuses two bookings on the same court time (NFR1, rule 3)."""

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from psycopg.errors import ExclusionViolation
from psycopg.types.range import TimestamptzRange

from app.schedule.bookings import TimeTaken, take_court_time
from tests.db.gyms import book, make_gym

SIX_TO_EIGHT = "[2027-01-13 02:00+00, 2027-01-13 04:00+00)"
EIGHT_TO_TEN = "[2027-01-13 04:00+00, 2027-01-13 06:00+00)"


def test_twenty_people_at_once_exactly_one_wins(setup_conn: psycopg.Connection) -> None:
    """Any deadlock would raise here, and fail the test."""
    gym = make_gym(setup_conn)
    full_court = gym.spaces["Full court"]
    start = datetime(2027, 1, 13, 2, tzinfo=UTC)
    during = TimestamptzRange(start, start + timedelta(hours=2))
    start_together = threading.Barrier(20)

    def try_to_book(_: int) -> bool:
        with psycopg.connect(os.environ["SETUP_DATABASE_URL"], autocommit=True) as conn:
            start_together.wait()
            try:
                with conn.transaction():
                    row = conn.execute(
                        "INSERT INTO reservations (venue_id, space_id, label, status) "
                        "VALUES (%s, %s, 'Team', 'booked') RETURNING id",
                        (gym.id, full_court),
                    ).fetchone()
                    assert row is not None
                    take_court_time(conn, gym.id, row[0], full_court, during)
                return True
            except TimeTaken:
                return False

    with ThreadPoolExecutor(20) as pool:
        wins = list(pool.map(try_to_book, range(20)))

    assert sum(wins) == 1
    assert setup_conn.execute("SELECT count(*) FROM reservations").fetchone() == (1,)
    assert setup_conn.execute("SELECT count(*) FROM reservation_units").fetchone() == (2,)


@pytest.mark.parametrize(
    ("first", "second"), [("Half court A", "Full court"), ("Full court", "Half court B")]
)
def test_half_and_full_court_block_each_other(
    setup_conn: psycopg.Connection, first: str, second: str
) -> None:
    gym = make_gym(setup_conn)
    book(setup_conn, gym, first, SIX_TO_EIGHT)

    with pytest.raises(ExclusionViolation, match="no_double_booking"):
        book(setup_conn, gym, second, SIX_TO_EIGHT)


def test_the_two_halves_can_be_booked_at_the_same_time(setup_conn: psycopg.Connection) -> None:
    gym = make_gym(setup_conn)
    book(setup_conn, gym, "Half court A", SIX_TO_EIGHT)
    book(setup_conn, gym, "Half court B", SIX_TO_EIGHT)


def test_back_to_back_bookings_are_allowed(setup_conn: psycopg.Connection) -> None:
    gym = make_gym(setup_conn)
    book(setup_conn, gym, "Full court", SIX_TO_EIGHT)
    book(setup_conn, gym, "Full court", EIGHT_TO_TEN)


def test_a_released_booking_frees_the_time(setup_conn: psycopg.Connection) -> None:
    gym = make_gym(setup_conn)
    old = book(setup_conn, gym, "Full court", SIX_TO_EIGHT)
    setup_conn.execute(
        "UPDATE reservation_units SET active = false WHERE reservation_id = %s", (old,)
    )
    book(setup_conn, gym, "Full court", SIX_TO_EIGHT)
