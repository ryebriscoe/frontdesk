"""The sample gym loads from one command, and loading it again changes nothing."""

import os
from datetime import UTC, datetime

import psycopg
import pytest

from app.seed import NotSafeToWipe, check_safe_to_wipe, wipe_and_seed
from app.template import TEMPLATE_ID, load_template
from tests.db.gyms import make_gym
from tests.db.test_access import TABLES_WITH_GYM_DATA, count


def counts(conn: psycopg.Connection) -> dict[str, int]:
    return {table: count(conn, table) for table in ["venues", *TABLES_WITH_GYM_DATA]}


def test_everything_loads(setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)
    loaded = counts(setup_conn)

    assert loaded["venues"] == 1
    assert (loaded["units"], loaded["spaces"], loaded["space_units"]) == (2, 3, 4)
    assert (loaded["rates"], loaded["opening_hours"]) == (21, 7)
    assert (loaded["requesters"], loaded["requests"]) == (12, 40)
    assert (loaded["discounts"], loaded["closures"], loaded["reservations"]) == (1, 4, 9)
    # AI runs are never made up (AGENTS rule 8).
    assert (loaded["runs"], loaded["run_steps"]) == (0, 0)


def test_loading_twice_makes_no_copies(setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)
    first = counts(setup_conn)
    load_template(setup_conn)
    assert counts(setup_conn) == first


def test_loading_updates_what_changed_and_leaves_other_gyms_alone(
    setup_conn: psycopg.Connection,
) -> None:
    other = make_gym(setup_conn, "Someone else")
    load_template(setup_conn)
    setup_conn.execute("UPDATE rates SET cents_per_hour = 1 WHERE venue_id = %s", (TEMPLATE_ID,))
    load_template(setup_conn)

    row = setup_conn.execute("SELECT min(cents_per_hour) FROM rates").fetchone()
    assert row is not None and row[0] > 1
    assert setup_conn.execute("SELECT 1 FROM venues WHERE id = %s", (other.id,)).fetchone()


def test_a_full_court_booking_takes_both_halves(setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)
    wrong = setup_conn.execute(
        "SELECT r.label FROM reservations r "
        "JOIN reservation_units ru ON ru.reservation_id = r.id "
        "GROUP BY r.id, r.label, ru.during "
        "HAVING count(*) <> (SELECT count(*) FROM space_units su WHERE su.space_id = r.space_id)"
    ).fetchall()
    assert wrong == []


def test_a_courts_size_matches_the_halves_it_uses(setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)
    rows = setup_conn.execute(
        "SELECT s.court_size, count(*) FROM spaces s JOIN space_units su ON su.space_id = s.id "
        "GROUP BY s.id ORDER BY 1, 2"
    ).fetchall()
    assert rows == [("full", 2), ("half", 1), ("half", 1)]


def test_bookings_stay_at_the_same_local_time_after_march_14(
    setup_conn: psycopg.Connection,
) -> None:
    load_template(setup_conn)
    row = setup_conn.execute(
        "SELECT lower(ru.during) FROM reservation_units ru "
        "JOIN reservations r ON r.id = ru.reservation_id WHERE r.label = 'Dance rehearsal'"
    ).fetchone()
    assert row == (datetime(2027, 3, 19, 2, tzinfo=UTC),)  # 7pm on March 18


def test_seed_wipes_other_gyms_first(setup_conn: psycopg.Connection) -> None:
    make_gym(setup_conn, "Left over")
    wipe_and_seed(os.environ["SETUP_DATABASE_URL"])
    assert setup_conn.execute("SELECT id FROM venues").fetchall() == [(TEMPLATE_ID,)]


NEON = "postgresql://frontdesk_setup:pw@ep-dev-123.us-east-2.aws.neon.tech/neondb"


def test_wiping_is_allowed_locally() -> None:
    check_safe_to_wipe("postgresql://frontdesk_setup:pw@db:5432/frontdesk", None)


@pytest.mark.parametrize("named", [None, "", "ep-main-999.us-east-2.aws.neon.tech"])
def test_wiping_anything_else_is_refused(named: str | None) -> None:
    with pytest.raises(NotSafeToWipe):
        check_safe_to_wipe(NEON, named)


def test_wiping_neon_dev_needs_its_exact_address() -> None:
    check_safe_to_wipe(NEON, "ep-dev-123.us-east-2.aws.neon.tech")
