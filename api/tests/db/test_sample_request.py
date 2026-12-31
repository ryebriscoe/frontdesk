"""The sample request, from its dates on, against the real tables."""

from datetime import date
from pathlib import Path
from uuid import UUID

import psycopg
import pytest

from app.db import venue_transaction
from app.imports.load import import_file
from app.pricing.price import MissingRate, Price, price_offers
from app.pricing.rules import load_price_rules
from app.schedule.calendar import Calendar, load_calendar
from app.schedule.conflicts import find_conflicts
from app.schedule.sessions import Session, build_sessions
from app.schedule.swaps import suggest_swaps
from app.template import TEMPLATE_ID, fixed_id, load_template
from tests.schedule.courts import LA, NOW, at
from tests.schedule.test_sessions import SAMPLE

FULL_COURT: UUID = fixed_id("space", "Full court")


@pytest.fixture(params=["sample gym", "after the messy bookings file"])
def gym(request: pytest.FixtureRequest, setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)
    if request.param != "sample gym":
        for kind in ("customers", "bookings"):
            raw = Path(f"sample_data/messy_{kind}.csv").read_bytes()
            assert import_file(TEMPLATE_ID, kind, "x.csv", raw).rows_added > 0


def sample_calendar(sessions: list[Session]) -> Calendar:
    with venue_transaction(TEMPLATE_ID) as conn:
        return load_calendar(conn, sessions)


@pytest.mark.usefixtures("gym")
def test_the_sample_has_exactly_3_conflicts() -> None:
    sessions = build_sessions(SAMPLE, LA, NOW)
    found = find_conflicts(sessions, FULL_COURT, sample_calendar(sessions))

    by_day = {
        session.start.astimezone(LA).date(): reason
        for session, reason in zip(sessions, found, strict=True)
        if reason
    }
    assert by_day == {
        date(2027, 1, 28): "Booked: Parent meeting",
        date(2027, 2, 16): "Booked: School tournament",
        date(2027, 3, 18): "Booked: Dance rehearsal",
    }


@pytest.mark.usefixtures("gym")
def test_released_bookings_and_other_gyms_do_not_count(setup_conn: psycopg.Connection) -> None:
    setup_conn.execute("UPDATE reservation_units SET active = false")
    sessions = build_sessions(SAMPLE, LA, NOW)
    found = find_conflicts(sessions, FULL_COURT, sample_calendar(sessions))
    assert found == [None] * 22


@pytest.mark.usefixtures("gym")
def test_each_conflict_in_the_sample_has_a_swap() -> None:
    sessions = build_sessions(SAMPLE, LA, NOW)
    calendar = sample_calendar(sessions)
    conflicts = find_conflicts(sessions, FULL_COURT, calendar)
    offers = suggest_swaps(sessions, FULL_COURT, conflicts, calendar, NOW)

    moved = [
        offer.session if offer else None
        for offer, reason in zip(offers, conflicts, strict=True)
        if reason
    ]
    assert moved == [
        at(date(2027, 1, 28), 19, 21),  # an hour later that day
        at(date(2027, 2, 19), 18, 20),  # Friday: Monday, Wednesday, and Thursday are taken
        at(date(2027, 3, 18), 17, 19),  # an hour earlier that day
    ]


def price_the_sample() -> Price:
    """The whole path: dates, conflicts, swaps, price."""
    sessions = build_sessions(SAMPLE, LA, NOW)
    with venue_transaction(TEMPLATE_ID) as conn:
        calendar = load_calendar(conn, sessions)
        rules = load_price_rules(conn)
    conflicts = find_conflicts(sessions, FULL_COURT, calendar)
    offers = suggest_swaps(sessions, FULL_COURT, conflicts, calendar, NOW)
    return price_offers(offers, rules, calendar.zone)


@pytest.mark.usefixtures("gym")
def test_the_sample_costs_2772_dollars() -> None:
    price = price_the_sample()
    assert (price.subtotal_cents, price.discount_cents, price.total_cents) == (
        308_000,
        30_800,
        277_200,
    )


@pytest.mark.usefixtures("gym")
def test_changing_the_rate_in_the_database_changes_the_price(
    setup_conn: psycopg.Connection,
) -> None:
    setup_conn.execute("UPDATE rates SET cents_per_hour = 8000 WHERE space_id = %s", (FULL_COURT,))
    price = price_the_sample()
    assert (price.subtotal_cents, price.total_cents) == (352_000, 316_800)


@pytest.mark.usefixtures("gym")
def test_discounts_that_are_off_do_not_count(setup_conn: psycopg.Connection) -> None:
    setup_conn.execute("UPDATE discounts SET is_active = false")
    assert price_the_sample().total_cents == 308_000


@pytest.mark.usefixtures("gym")
def test_a_missing_rate_in_the_database_goes_to_the_owner(setup_conn: psycopg.Connection) -> None:
    setup_conn.execute("DELETE FROM rates WHERE weekday = 3")
    with pytest.raises(MissingRate, match="Thursday"):
        price_the_sample()
