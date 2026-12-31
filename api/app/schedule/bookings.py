"""Takes court time for a booking. The database decides who gets it (NFR1)."""

from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.types.range import Range


class TimeTaken(Exception):
    """Another booking already has some or all of this court time."""


def take_court_time(
    conn: psycopg.Connection,
    venue_id: UUID,
    reservation_id: UUID,
    space_id: UUID,
    during: Range[datetime],
) -> None:
    """Add one row per half the space uses. Raises TimeTaken if any half is taken.

    Call it inside a transaction, so a refusal also undoes the rows before it.

    ON CONFLICT is what keeps people booking at the same moment from deadlocking:
    a plain INSERT makes them wait for each other until Postgres kills all but one,
    a second at a time.
    """
    wanted = conn.execute(
        "SELECT count(*) FROM space_units WHERE space_id = %s", (space_id,)
    ).fetchone()
    taken = conn.execute(
        "INSERT INTO reservation_units (venue_id, reservation_id, unit_id, during) "
        "SELECT %s, %s, unit_id, %s FROM space_units WHERE space_id = %s ORDER BY unit_id "
        "ON CONFLICT ON CONSTRAINT no_double_booking DO NOTHING",
        (venue_id, reservation_id, during, space_id),
    ).rowcount
    if wanted is None or taken == 0 or taken != wanted[0]:
        raise TimeTaken
