"""Loads a CSV: good rows are added, bad ones go to the review list (FR59, FR60)."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb
from psycopg.types.range import TimestamptzRange

from app.db import venue_transaction
from app.errors import not_found, server_error
from app.imports.parse import Row, parse_csv
from app.imports.rules import Booking, Customer, Gym, Issue, check_booking, check_customer
from app.schedule.bookings import TimeTaken, take_court_time

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImportResult:
    id: UUID
    kind: str
    file_name: str
    rows_total: int
    rows_added: int
    rows_unchanged: int
    rows_rejected: int
    issues: list[Issue]


def import_file(venue_id: UUID, kind: str, file_name: str, raw: bytes) -> ImportResult:
    rows = parse_csv(kind, raw)
    try:
        with venue_transaction(venue_id) as conn:
            batch_id = _new_batch(conn, venue_id, kind, file_name, len(rows))
            if kind == "customers":
                added, unchanged, issues = _load_customers(conn, venue_id, rows)
            else:
                added, unchanged, issues = _load_bookings(conn, venue_id, rows)
            _finish(conn, venue_id, batch_id, added, unchanged, issues)
            result = _read(conn, batch_id)
    except psycopg.Error as error:
        # Postgres repeats the row's values in its message, so only the code is logged.
        log.error("import failed", extra={"kind": kind, "sqlstate": error.sqlstate})
        raise server_error() from None
    log.info(
        "import finished",
        extra={
            "kind": kind,
            "rows_total": result.rows_total,
            "rows_added": result.rows_added,
            "rows_unchanged": result.rows_unchanged,
            "rows_rejected": result.rows_rejected,
        },
    )
    return result


def read_import(venue_id: UUID, batch_id: UUID) -> ImportResult:
    with venue_transaction(venue_id) as conn:
        return _read(conn, batch_id)


Loaded = tuple[int, int, list[Issue]]  # added, already here, set aside


def _load_customers(conn: psycopg.Connection, venue_id: UUID, rows: list[Row]) -> Loaded:
    def save(customer: Customer) -> bool:
        return _add_customer(conn, venue_id, customer)

    return _load(conn, rows, check_customer, lambda c: c.contact, "customer", save)


def _load_bookings(conn: psycopg.Connection, venue_id: UUID, rows: list[Row]) -> Loaded:
    gym = _read_gym(conn)

    def check(row: Row) -> Booking | list[Issue]:
        return check_booking(row, gym)

    def save(booking: Booking) -> bool:
        return _add_booking(conn, venue_id, booking)

    return _load(conn, rows, check, lambda b: b.ref, "booking", save)


def _load[T](
    conn: psycopg.Connection,
    rows: list[Row],
    check: Callable[[Row], T | list[Issue]],
    key_of: Callable[[T], object],
    noun: str,
    save: Callable[[T], bool],
) -> Loaded:
    added = unchanged = 0
    issues: list[Issue] = []
    kept: set[object] = set()
    for row in rows:
        checked = check(row)
        if isinstance(checked, list):
            issues += checked
            continue
        key = key_of(checked)
        if key in kept:
            issues.append(
                Issue(
                    row.number,
                    "repeated_in_file",
                    f"This {noun} is already in this file. The first one was kept.",
                    row.cells,
                )
            )
            continue
        try:
            with conn.transaction():  # a savepoint, so one bad row never undoes the others
                is_new = save(checked)
        except TimeTaken:
            issues.append(
                Issue(
                    row.number,
                    "overlaps_booking",
                    "This court is already booked for some or all of that time.",
                    row.cells,
                )
            )
            continue
        kept.add(key)
        added += is_new
        unchanged += not is_new
    return added, unchanged, issues


def _add_customer(conn: psycopg.Connection, venue_id: UUID, customer: Customer) -> bool:
    kind, value = customer.contact
    return (
        conn.execute(
            "INSERT INTO requesters (venue_id, name, contact_type, contact_value) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (venue_id, customer.name, kind, value),
        ).rowcount
        == 1
    )


def _add_booking(conn: psycopg.Connection, venue_id: UUID, booking: Booking) -> bool:
    new = conn.execute(
        "INSERT INTO reservations (venue_id, space_id, requester_id, external_ref, label, status) "
        "VALUES (%s, %s, %s, %s, %s, 'booked') "
        "ON CONFLICT (venue_id, external_ref) DO NOTHING RETURNING id",
        (venue_id, booking.space_id, booking.customer_id, booking.ref, booking.label),
    ).fetchone()
    if new is None:
        return False
    during = TimestamptzRange(booking.start, booking.end)
    take_court_time(conn, venue_id, new[0], booking.space_id, during)
    return True


def _read_gym(conn: psycopg.Connection) -> Gym:
    zone = conn.execute("SELECT time_zone FROM venues").fetchone()
    if zone is None:
        raise not_found()
    return Gym(
        zone=ZoneInfo(zone[0]),
        courts={name.lower(): id_ for id_, name in conn.execute("SELECT id, name FROM spaces")},
        customers={
            (kind, value): id_
            for id_, kind, value in conn.execute(
                "SELECT id, contact_type, contact_value FROM requesters"
            )
        },
    )


def _new_batch(
    conn: psycopg.Connection, venue_id: UUID, kind: str, file_name: str, rows_total: int
) -> UUID:
    row = conn.execute(
        "INSERT INTO import_batches (venue_id, kind, file_name, rows_total) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (venue_id, kind, file_name, rows_total),
    ).fetchone()
    assert row is not None
    batch_id: UUID = row[0]
    return batch_id


def _finish(
    conn: psycopg.Connection,
    venue_id: UUID,
    batch_id: UUID,
    added: int,
    unchanged: int,
    issues: list[Issue],
) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO import_issues (venue_id, batch_id, row_number, rule, detail, row_data) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (venue_id, batch_id, i.row_number, i.rule, i.detail, Jsonb(i.row_data))
                for i in issues
            ],
        )
    rejected = len({issue.row_number for issue in issues})
    conn.execute(
        "UPDATE import_batches SET rows_added = %s, rows_unchanged = %s, rows_rejected = %s "
        "WHERE id = %s",
        (added, unchanged, rejected, batch_id),
    )


def _read(conn: psycopg.Connection, batch_id: UUID) -> ImportResult:
    batch = conn.execute(
        "SELECT id, kind, file_name, rows_total, rows_added, rows_unchanged, rows_rejected "
        "FROM import_batches WHERE id = %s",
        (batch_id,),
    ).fetchone()
    if batch is None:
        raise not_found()
    issues = conn.execute(
        "SELECT row_number, rule, detail, row_data FROM import_issues WHERE batch_id = %s "
        "ORDER BY row_number, rule",
        (batch_id,),
    )
    id_, kind, file_name, total, added, unchanged, rejected = batch
    return ImportResult(
        id=id_,
        kind=kind,
        file_name=file_name,
        rows_total=total,
        rows_added=added,
        rows_unchanged=unchanged,
        rows_rejected=rejected,
        issues=[Issue(*issue) for issue in issues],
    )
