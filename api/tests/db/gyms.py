"""Small helpers to build a gym with two halves, sold as full, half A, and half B."""

from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg


@dataclass(frozen=True)
class Gym:
    id: UUID
    units: dict[str, UUID]
    spaces: dict[str, UUID]


def make_gym(conn: psycopg.Connection, name: str = "Test gym") -> Gym:
    gym = Gym(
        id=uuid4(),
        units={"A": uuid4(), "B": uuid4()},
        spaces={"Full court": uuid4(), "Half court A": uuid4(), "Half court B": uuid4()},
    )
    conn.execute(
        "INSERT INTO venues (id, name, time_zone) VALUES (%s, %s, 'America/Los_Angeles')",
        (gym.id, name),
    )
    for unit, unit_id in gym.units.items():
        conn.execute(
            "INSERT INTO units (id, venue_id, name) VALUES (%s, %s, %s)", (unit_id, gym.id, unit)
        )
    for space, space_id in gym.spaces.items():
        conn.execute(
            "INSERT INTO spaces (id, venue_id, name, court_size) VALUES (%s, %s, %s, %s)",
            (space_id, gym.id, space, "full" if space == "Full court" else "half"),
        )
        for unit in units_of(space):
            conn.execute(
                "INSERT INTO space_units (venue_id, space_id, unit_id) VALUES (%s, %s, %s)",
                (gym.id, space_id, gym.units[unit]),
            )
    return gym


def units_of(space: str) -> list[str]:
    return ["A", "B"] if space == "Full court" else [space[-1]]


def book(conn: psycopg.Connection, gym: Gym, space: str, during: str, label: str = "Team") -> UUID:
    """Book a space in one transaction, one row per half. Raises if the time is taken."""
    booking_id = uuid4()
    with conn.transaction():
        conn.execute(
            "INSERT INTO reservations (id, venue_id, space_id, label, status) "
            "VALUES (%s, %s, %s, %s, 'booked')",
            (booking_id, gym.id, gym.spaces[space], label),
        )
        for unit in units_of(space):
            conn.execute(
                "INSERT INTO reservation_units (venue_id, reservation_id, unit_id, during) "
                "VALUES (%s, %s, %s, %s::tstzrange)",
                (gym.id, booking_id, gym.units[unit], during),
            )
    return booking_id
