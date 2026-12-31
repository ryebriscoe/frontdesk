"""Good rows load, bad rows are set aside with a reason, and nothing is ever loaded twice."""

import logging
from collections import Counter
from pathlib import Path
from uuid import UUID

import psycopg
import pytest

from app.db import venue_transaction
from app.errors import AppError
from app.imports import load
from app.imports.load import ImportResult, import_file
from app.template import TEMPLATE_ID, load_template

SAMPLES = Path("sample_data")
CUSTOMERS = "name,email,phone\n"
BOOKINGS = "booking_id,customer_contact,court,date,start,end,label\n"
JORDAN = "jordan.reyes@example.com"


@pytest.fixture(autouse=True)
def sample_gym(setup_conn: psycopg.Connection) -> None:
    load_template(setup_conn)


def run(kind: str, text: str | bytes) -> ImportResult:
    raw = text if isinstance(text, bytes) else text.encode()
    return import_file(TEMPLATE_ID, kind, "old.csv", raw)


def rules(result: ImportResult) -> list[tuple[int, str]]:
    return [(issue.row_number, issue.rule) for issue in result.issues]


def counts(result: ImportResult) -> tuple[int, int, int, int]:
    return (result.rows_total, result.rows_added, result.rows_unchanged, result.rows_rejected)


def one(conn: psycopg.Connection, query: str) -> object:
    row = conn.execute(query).fetchone()
    assert row is not None
    return row[0]


def test_the_messy_customers_file() -> None:
    result = run("customers", (SAMPLES / "messy_customers.csv").read_bytes())

    assert counts(result) == (24, 12, 3, 9)
    assert rules(result) == [
        (7, "missing_value"),  # no name
        (8, "bad_contact"),  # [at]
        (10, "bad_contact"),  # 7 digit phone
        (11, "missing_value"),  # no contact
        (12, "repeated_in_file"),  # same email, different capitals
        (18, "bad_contact"),  # no .com
        (20, "repeated_in_file"),  # same phone, different brackets
        (22, "bad_contact"),  # Excel turned the phone into 1.83156E+10
        (25, "missing_value"),  # a comma in the name pushed the cells over
    ]


def test_the_messy_bookings_file() -> None:
    result = run("bookings", (SAMPLES / "messy_bookings.csv").read_bytes())

    assert counts(result) == (20, 9, 0, 11)
    assert rules(result) == [
        (6, "overlaps_booking"),
        (7, "unknown_court"),
        (9, "unknown_customer"),
        (10, "bad_date"),  # April 31
        (11, "end_before_start"),
        (12, "bad_contact"),  # this row breaks three rules
        (12, "bad_date"),
        (12, "missing_value"),
        (13, "repeated_in_file"),
        (15, "bad_date"),  # 4/6/27
        (16, "missing_value"),  # no booking ID
        (18, "overlaps_booking"),  # half court A inside a full court booking
        (20, "bad_date"),  # 7:00, morning or evening?
    ]


def test_the_two_files_trip_every_rule() -> None:
    seen: Counter[str] = Counter()
    for kind in ("customers", "bookings"):
        result = run(kind, (SAMPLES / f"messy_{kind}.csv").read_bytes())
        seen.update(issue.rule for issue in result.issues)
    assert set(seen) == {
        "missing_value", "bad_contact", "bad_date", "end_before_start", "unknown_court",
        "unknown_customer", "repeated_in_file", "overlaps_booking",
    }  # fmt: skip


@pytest.mark.parametrize("kind", ["customers", "bookings"])
def test_the_same_file_twice_adds_nothing(kind: str, setup_conn: psycopg.Connection) -> None:
    raw = (SAMPLES / f"messy_{kind}.csv").read_bytes()
    table = "requesters" if kind == "customers" else "reservation_units"
    first = run(kind, raw)
    rows = one(setup_conn, f"SELECT count(*) FROM {table}")  # noqa: S608
    second = run(kind, raw)

    assert second.rows_added == 0
    assert second.rows_unchanged == first.rows_added + first.rows_unchanged
    assert second.rows_rejected == first.rows_rejected
    assert one(setup_conn, f"SELECT count(*) FROM {table}") == rows  # noqa: S608


def test_a_refused_booking_leaves_nothing_behind(setup_conn: psycopg.Connection) -> None:
    """Half A is free but half B is taken, so the full court booking must not keep half A."""
    result = run(
        "bookings",
        BOOKINGS
        + f"X1,{JORDAN},Half court B,2027-05-04,18:00,20:00,First\n"
        + f"X2,{JORDAN},Full court,2027-05-04,18:00,20:00,Second\n"
        + f"X3,{JORDAN},Half court A,2027-05-04,18:00,20:00,Third\n",
    )
    assert rules(result) == [(3, "overlaps_booking")]
    assert result.rows_added == 2
    assert one(setup_conn, "SELECT count(*) FROM reservations WHERE external_ref = 'X2'") == 0


def test_a_good_row_counts_even_if_an_earlier_copy_was_bad() -> None:
    result = run(
        "bookings",
        BOOKINGS
        + f"X1,{JORDAN},Full court,not a date,18:00,20:00,Team\n"
        + f"X1,{JORDAN},Full court,2027-05-04,18:00,20:00,Team\n",
    )
    assert rules(result) == [(2, "bad_date")]
    assert result.rows_added == 1


def test_a_time_the_clocks_skip_is_a_bad_date() -> None:
    result = run("bookings", BOOKINGS + f"X1,{JORDAN},Full court,2027-03-14,02:30,04:00,Early\n")
    assert rules(result) == [(2, "bad_date")]


def test_the_row_is_kept_as_it_arrived(setup_conn: psycopg.Connection) -> None:
    run("customers", CUSTOMERS + "  Ellen ,ellen[at]example.com,\n")
    assert one(setup_conn, "SELECT row_data FROM import_issues") == {
        "name": "  Ellen ",
        "email": "ellen[at]example.com",
        "phone": "",
    }


def test_counts_are_saved(setup_conn: psycopg.Connection) -> None:
    result = run("customers", CUSTOMERS + "A,a@example.com,\nB,,\n")
    row = setup_conn.execute(
        "SELECT id, kind, file_name, rows_total, rows_added, rows_unchanged, rows_rejected "
        "FROM import_batches"
    ).fetchone()
    assert row == (result.id, "customers", "old.csv", 2, 1, 0, 1)


def test_blank_lines_are_skipped_but_row_numbers_still_match_the_spreadsheet() -> None:
    result = run("customers", CUSTOMERS + "A,a@example.com,\n\n,,\nB,,\n")
    assert result.rows_total == 2
    assert rules(result) == [(5, "missing_value")]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"name,email\nA,a@example.com\n", "This file is missing a column: phone."),
        (b"", "This file is empty."),
        (b"name,email,phone\nJos\xe9,j@example.com,\n", "This file is not plain CSV text."),
        (b"name,email,phone\nA\x00,a@example.com,\n", "This file is not plain CSV text."),
        (b"name,email,phone,email\n", "This file has two columns called email."),
        (b"name,email,phone\n" + b"A,a@example.com,\n" * 2001,
         "Files can be up to 1 MB and 2,000 rows."),
        (b"x" * 1_000_001, "Files can be up to 1 MB and 2,000 rows."),
    ],
)  # fmt: skip
def test_a_file_that_cannot_be_used_loads_nothing(
    raw: bytes, message: str, setup_conn: psycopg.Connection
) -> None:
    with pytest.raises(AppError) as problem:
        run("customers", raw)
    assert problem.value.message == message
    assert one(setup_conn, "SELECT count(*) FROM import_batches") == 0


def test_an_excel_file_with_a_byte_order_mark_and_extra_columns_works() -> None:
    text = "\ufeffPhone, NAME ,Email,Notes\r\n,Ana,ana@example.com,likes mornings\r\n"
    assert counts(run("customers", text)) == (1, 1, 0, 0)


def test_formulas_are_kept_as_plain_text(setup_conn: psycopg.Connection) -> None:
    run("customers", CUSTOMERS + "=1+1,formula@example.com,\n")
    query = "SELECT name FROM requesters WHERE contact_value = 'formula@example.com'"
    assert one(setup_conn, query) == "=1+1"


def test_row_contents_never_reach_the_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    run("customers", CUSTOMERS + "Zebediah Quill,zeb@example.com,\nZebediah Quill,zeb[at]x,\n")
    assert "import finished" in caplog.text
    everything = " ".join(str(vars(record)) for record in caplog.records)
    assert "Zebediah" not in everything and "zeb" not in everything


def test_a_database_error_does_not_leak_the_row(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Postgres puts the row's values in its error text, so that text is never logged."""

    def fail(*_: object) -> None:
        raise psycopg.errors.UniqueViolation("Key (name)=(Zebediah Quill) already exists")

    monkeypatch.setattr(load, "_add_customer", fail)
    with pytest.raises(AppError) as problem:
        run("customers", CUSTOMERS + "Zebediah Quill,zeb@example.com,\n")
    assert problem.value.status == 500
    assert problem.value.__cause__ is None and problem.value.__suppress_context__
    assert "Zebediah" not in " ".join(str(vars(record)) for record in caplog.records)


def test_one_gyms_import_is_hidden_from_another(setup_conn: psycopg.Connection) -> None:
    run("customers", CUSTOMERS + "B,,\n")
    other = "00000000-0000-0000-0000-000000000001"
    setup_conn.execute("INSERT INTO venues (id, name, time_zone) VALUES (%s, 'B', 'UTC')", (other,))
    with venue_transaction(UUID(other)) as conn:
        assert one(conn, "SELECT count(*) FROM import_issues") == 0
