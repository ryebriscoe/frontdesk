from datetime import date

import pytest

from app.imports.rules import clean_contact, read_date, read_time


@pytest.mark.parametrize(
    ("text", "cleaned"),
    [
        (" BEN.CHO@Example.com ", ("email", "ben.cho@example.com")),
        ("(831) 555-0162", ("phone", "18315550162")),
        ("+1 831 555 0163", ("phone", "18315550163")),
        ("8315550166", ("phone", "18315550166")),
        ("+44 20 7946 0958", ("phone", "442079460958")),
    ],
)
def test_contacts_are_cleaned(text: str, cleaned: tuple[str, str]) -> None:
    assert clean_contact(text) == cleaned


@pytest.mark.parametrize(
    "text",
    ["a[at]example.com", "a@example", "a b@example.com", "555-0165", "1.83156E+10", "call me",
     "831-555-0162 x12", "0315550162"],
)  # fmt: skip
def test_contacts_that_cannot_be_right(text: str) -> None:
    assert clean_contact(text) is None


@pytest.mark.parametrize("text", ["2026-10-08", "10/8/2026", "10/08/2026"])
def test_dates_that_can_be_read(text: str) -> None:
    assert read_date(text) == date(2026, 10, 8)


@pytest.mark.parametrize("text", ["2027-04-31", "13/1/2027", "4/6/27", "sometime", "2027-4", ""])
def test_dates_that_are_never_guessed(text: str) -> None:
    assert read_date(text) is None


@pytest.mark.parametrize(
    ("text", "minutes"),
    [("18:00", 1080), ("08:30", 510), ("6pm", 1080), ("6:30 PM", 1110), ("12:00 am", 0),
     ("12 PM", 720), ("24:00", 1440)],
)  # fmt: skip
def test_times_that_can_be_read(text: str, minutes: int) -> None:
    assert read_time(text) == minutes


@pytest.mark.parametrize("text", ["7:00", "7", "25:00", "18:60", "13pm", "0am", "evening", "24:30"])
def test_times_that_are_never_guessed(text: str) -> None:
    """7:00 could be morning or evening, so the owner has to say."""
    assert read_time(text) is None
