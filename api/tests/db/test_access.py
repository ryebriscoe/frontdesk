"""One gym can never see or change another's rows, and the app can only do what it needs."""

from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.errors import InsufficientPrivilege

from app.db import get_pool, venue_transaction
from tests.db.gyms import Gym, book, make_gym

TABLES_WITH_GYM_DATA = [
    "units", "spaces", "space_units", "opening_hours", "closures", "rates", "discounts",
    "requesters", "reservations", "reservation_units", "import_batches", "import_issues",
    "requests", "quotes", "quote_sessions", "price_snapshots", "approvals", "runs", "run_steps",
    "outbox",
]  # fmt: skip


def fill_every_table(conn: psycopg.Connection) -> Gym:
    """A gym with at least one row in every table that holds gym data."""
    gym = make_gym(conn, "Full gym")
    full = gym.spaces["Full court"]
    during = "[2027-01-13 02:00+00, 2027-01-13 04:00+00)"
    person, request, quote, run, batch = (uuid4() for _ in range(5))
    rows: list[tuple[str, tuple[object, ...]]] = [
        ("INSERT INTO demo_sessions VALUES (%s, %s, now())", (uuid4().hex, gym.id)),
        ("INSERT INTO opening_hours (venue_id, weekday, start_minute, end_minute) "
         "VALUES (%s, 0, 480, 1320)", (gym.id,)),
        ("INSERT INTO closures (venue_id, during, reason) VALUES (%s, %s, 'Holiday')",
         (gym.id, during)),
        ("INSERT INTO rates (venue_id, space_id, weekday, start_minute, end_minute, "
         "cents_per_hour) VALUES (%s, %s, 0, 480, 1320, 100)", (gym.id, full)),
        ("INSERT INTO discounts (venue_id, name, percent) VALUES (%s, 'Long', 5)", (gym.id,)),
        ("INSERT INTO requesters (id, venue_id, name, contact_type, contact_value) "
         "VALUES (%s, %s, 'Made Up', 'email', 'made.up@example.com')", (person, gym.id)),
        ("INSERT INTO import_batches (id, venue_id, kind, file_name, rows_total) "
         "VALUES (%s, %s, 'customers', 'a.csv', 1)", (batch, gym.id)),
        ("INSERT INTO import_issues (venue_id, batch_id, row_number, rule, detail, row_data) "
         "VALUES (%s, %s, 2, 'bad_contact', 'x', '{}')", (gym.id, batch)),
        ("INSERT INTO requests (id, venue_id, requester_id, message) VALUES (%s, %s, %s, 'Hi')",
         (request, gym.id, person)),
        ("INSERT INTO quotes (id, venue_id, request_id, subtotal_cents, total_cents, draft_text, "
         "draft_source, reply_text) VALUES (%s, %s, %s, 200, 200, 'x', 'template', 'x')",
         (quote, gym.id, request)),
        ("INSERT INTO quote_sessions (venue_id, quote_id, position, requested_space_id, "
         "requested_during, offered_space_id, offered_during, price_cents) "
         "VALUES (%s, %s, 1, %s, %s, %s, %s, 200)", (gym.id, quote, full, during, full, during)),
        ("INSERT INTO price_snapshots VALUES (%s, %s, '{}', '[]')", (quote, gym.id)),
        ("INSERT INTO approvals (quote_id, venue_id) VALUES (%s, %s)", (quote, gym.id)),
        ("INSERT INTO runs (id, venue_id, request_id, quote_id, status, model, prompt_version) "
         "VALUES (%s, %s, %s, %s, 'done', 'm', 'v1')", (run, gym.id, request, quote)),
        ("INSERT INTO run_steps (venue_id, run_id, position, kind, name, input, duration_ms) "
         "VALUES (%s, %s, 1, 'tool', 't', '{}', 1)", (gym.id, run)),
        ("INSERT INTO outbox (venue_id, quote_id, kind) VALUES (%s, %s, 'crm_quote')",
         (gym.id, quote)),
    ]  # fmt: skip
    for query, values in rows:
        conn.execute(query, values)
    book(conn, gym, "Full court", during)
    return gym


def count(conn: psycopg.Connection, table: str) -> int:
    row = conn.execute(
        psycopg.sql.SQL("SELECT count(*) FROM {}").format(psycopg.sql.Identifier(table))
    ).fetchone()
    assert row is not None
    return int(row[0])


def test_one_gym_cannot_read_another(setup_conn: psycopg.Connection) -> None:
    full = fill_every_table(setup_conn)
    other = UUID(int=1)
    setup_conn.execute("INSERT INTO venues (id, name, time_zone) VALUES (%s, 'B', 'UTC')", (other,))

    with venue_transaction(full.id) as conn:
        assert all(count(conn, table) >= 1 for table in [*TABLES_WITH_GYM_DATA, "venues"])
    with venue_transaction(other) as conn:
        assert {table: count(conn, table) for table in TABLES_WITH_GYM_DATA} == dict.fromkeys(
            TABLES_WITH_GYM_DATA, 0
        )


def test_no_gym_set_returns_nothing(setup_conn: psycopg.Connection) -> None:
    fill_every_table(setup_conn)
    with get_pool().connection() as conn:
        assert all(count(conn, table) == 0 for table in [*TABLES_WITH_GYM_DATA, "venues"])


def test_the_gym_is_forgotten_when_the_transaction_ends(setup_conn: psycopg.Connection) -> None:
    """Otherwise the next visitor to get this pooled connection would see the last gym."""
    gym = make_gym(setup_conn)
    with get_pool().connection() as conn:
        with venue_transaction(gym.id, conn):
            assert count(conn, "units") == 2
        assert count(conn, "units") == 0


def test_one_gym_cannot_change_or_add_to_another(setup_conn: psycopg.Connection) -> None:
    full = fill_every_table(setup_conn)
    other = make_gym(setup_conn, "Other")

    with venue_transaction(other.id) as conn:
        assert conn.execute("UPDATE requests SET status = 'closed'").rowcount == 0
    with pytest.raises(InsufficientPrivilege), venue_transaction(other.id) as conn:
        conn.execute("INSERT INTO requests (venue_id, message) VALUES (%s, 'x')", (full.id,))


@pytest.mark.parametrize(
    "query",
    [
        "UPDATE rates SET cents_per_hour = 1",
        "INSERT INTO discounts (venue_id, name, percent) SELECT id, 'Free', 100 FROM venues",
        "UPDATE quotes SET total_cents = 0, discount_cents = subtotal_cents",
        "UPDATE quotes SET draft_text = 'changed'",
        "UPDATE price_snapshots SET rules = '{}'",
        "UPDATE reservations SET status = 'released'",
        "DELETE FROM approvals",
        "DELETE FROM requests",
        "SELECT * FROM demo_sessions",
        "SELECT * FROM rate_limits",
        "SELECT * FROM alembic_version",
    ],
)
def test_the_app_user_cannot(setup_conn: psycopg.Connection, query: str) -> None:
    gym = fill_every_table(setup_conn)
    with pytest.raises(InsufficientPrivilege), venue_transaction(gym.id) as conn:
        conn.execute(query)


def test_every_table_with_a_gym_has_row_security(setup_conn: psycopg.Connection) -> None:
    """Catches a new table added later without its access rule."""
    unprotected = setup_conn.execute(
        "SELECT DISTINCT c.relname FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid "
        "WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' "
        "AND a.attname = 'venue_id' AND NOT c.relrowsecurity"
    ).fetchall()
    assert unprotected == [("demo_sessions",)]  # no access at all for the app user


def test_deleting_a_gym_clears_all_of_its_data(setup_conn: psycopg.Connection) -> None:
    gym = fill_every_table(setup_conn)
    setup_conn.execute("DELETE FROM venues WHERE id = %s", (gym.id,))
    left = {t: count(setup_conn, t) for t in [*TABLES_WITH_GYM_DATA, "demo_sessions"]}
    assert set(left.values()) == {0}
