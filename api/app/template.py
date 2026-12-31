"""Loads the sample gym that every demo is copied from.

It only adds or updates rows with fixed IDs and never deletes, so it is the one
data command allowed on the live database (DESIGN 17):

    python -m app.template

The gym itself, prices included, is data in `sample_data/gym.json`.
"""

import json
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

import psycopg
from psycopg import sql
from psycopg.types.range import TimestamptzRange

from app.schedule.localtime import minutes_of, to_utc
from app.settings import get_settings

GYM_FILE = Path(__file__).parent.parent / "sample_data" / "gym.json"

# Every ID is worked out from this one and a name, so each load gives the same IDs.
_NAMESPACE = UUID("5f2c7a52-6f0e-4c57-9d0c-3b1f4f8d2a10")


def fixed_id(kind: str, *name: object) -> UUID:
    return uuid5(_NAMESPACE, "/".join([kind, *map(str, name)]))


TEMPLATE_ID = fixed_id("venue")


def load_template(conn: psycopg.Connection) -> None:
    """Add or update the whole sample gym in one transaction."""
    gym = json.loads(GYM_FILE.read_text(encoding="utf-8"))
    # A pipeline sends the rows together instead of waiting for each answer.
    with conn.transaction(), conn.pipeline():
        for table, row in _rows(gym):
            _save(conn, table, row)


def _save(conn: psycopg.Connection, table: str, row: dict[str, Any]) -> None:
    key = ("space_id", "unit_id") if table == "space_units" else ("id",)
    names = [sql.Identifier(column) for column in row]
    conn.execute(
        sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO UPDATE SET {}").format(
            sql.Identifier(table),
            sql.SQL(", ").join(names),
            sql.SQL(", ").join([sql.Placeholder()] * len(row)),
            sql.SQL(", ").join(map(sql.Identifier, key)),
            sql.SQL(", ").join(sql.SQL("{0} = EXCLUDED.{0}").format(name) for name in names),
        ),
        list(row.values()),
    )


def _rows(gym: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every row of the sample gym, parents before children."""
    zone = ZoneInfo(gym["venue"]["time_zone"])
    venue = {"venue_id": TEMPLATE_ID}

    def during(day: str, start: str, end: str) -> TimestamptzRange:
        on = date.fromisoformat(day)
        return TimestamptzRange(
            to_utc(on, minutes_of(start), zone), to_utc(on, minutes_of(end), zone)
        )

    yield "venues", {"id": TEMPLATE_ID, "is_template": True, **gym["venue"]}

    for name in gym["units"]:
        yield "units", {"id": fixed_id("unit", name), **venue, "name": name}

    units_of = {space["name"]: space["units"] for space in gym["spaces"]}
    for space in gym["spaces"]:
        space_id = fixed_id("space", space["name"])
        yield (
            "spaces",
            {
                "id": space_id,
                **venue,
                "name": space["name"],
                "court_size": space["court_size"],
            },
        )
        for unit in space["units"]:
            yield (
                "space_units",
                {
                    **venue,
                    "space_id": space_id,
                    "unit_id": fixed_id("unit", unit),
                },
            )

    for hours in gym["opening_hours"]:
        for weekday in hours["weekdays"]:
            yield (
                "opening_hours",
                {
                    "id": fixed_id("hours", weekday, hours["start"]),
                    **venue,
                    "weekday": weekday,
                    "start_minute": minutes_of(hours["start"]),
                    "end_minute": minutes_of(hours["end"]),
                },
            )

    for closure in gym["closures"]:
        unit = closure["unit"]
        yield (
            "closures",
            {
                "id": fixed_id("closure", closure["date"], unit),
                **venue,
                "unit_id": fixed_id("unit", unit) if unit else None,
                "during": during(closure["date"], closure["start"], closure["end"]),
                "reason": closure["reason"],
            },
        )

    for rate in gym["rates"]:
        for weekday in rate["weekdays"]:
            yield (
                "rates",
                {
                    "id": fixed_id("rate", rate["space"], weekday, rate["start"]),
                    **venue,
                    "space_id": fixed_id("space", rate["space"]),
                    "weekday": weekday,
                    "start_minute": minutes_of(rate["start"]),
                    "end_minute": minutes_of(rate["end"]),
                    "cents_per_hour": rate["cents_per_hour"],
                },
            )

    for discount in gym["discounts"]:
        yield "discounts", {"id": fixed_id("discount", discount["name"]), **venue, **discount}

    for customer in gym["customers"]:
        yield (
            "requesters",
            {
                "id": fixed_id("customer", customer["name"]),
                **venue,
                "name": customer["name"],
                "contact_type": "email" if "@" in customer["contact"] else "phone",
                "contact_value": customer["contact"],
            },
        )

    for booking in gym["bookings"]:
        booking_id = fixed_id("booking", booking["label"])
        yield (
            "reservations",
            {
                "id": booking_id,
                **venue,
                "space_id": fixed_id("space", booking["space"]),
                "requester_id": fixed_id("customer", booking["customer"]),
                "label": booking["label"],
                "status": "booked",
            },
        )
        for day in _dates(booking):
            for unit in units_of[booking["space"]]:
                yield (
                    "reservation_units",
                    {
                        "id": fixed_id("booking", booking["label"], day, unit),
                        **venue,
                        "reservation_id": booking_id,
                        "unit_id": fixed_id("unit", unit),
                        "during": during(day, booking["start"], booking["end"]),
                    },
                )

    for number, past in enumerate(gym["past_requests"]):
        received = datetime.fromisoformat(past["received"]).replace(tzinfo=zone)
        yield (
            "requests",
            {
                "id": fixed_id("past request", number),
                **venue,
                "requester_id": fixed_id("customer", past["customer"]),
                "message": past["message"],
                "status": past["status"],
                "created_at": received,
            },
        )


def _dates(booking: dict[str, Any]) -> Iterator[str]:
    day, last = date.fromisoformat(booking["first"]), date.fromisoformat(booking["last"])
    while day <= last:
        text = day.isoformat()
        if day.weekday() in booking["weekdays"] and text not in booking.get("skip", []):
            yield text
        day += timedelta(days=1)


def main() -> None:
    url = get_settings().setup_database_url
    if not url:
        raise SystemExit("SETUP_DATABASE_URL is not set. See .env.example.")
    with psycopg.connect(url) as conn:
        load_template(conn)
    print("Sample gym loaded.")


if __name__ == "__main__":
    main()
