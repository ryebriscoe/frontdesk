"""The rules a row must pass (BACKEND-SCHEMA 5). A row is never fixed by guessing."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from app.imports.parse import Row
from app.schedule.localtime import MINUTES_IN_DAY, TimeDoesNotExist, to_utc

Contact = tuple[str, str]  # type and cleaned value

_EMAIL = re.compile(r"[^@\s,;<>\"()]+@[a-z0-9-]+(\.[a-z0-9-]+)+")
_PHONE = re.compile(r"\+?[\d\s().-]+")
_ISO_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_US_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_TIME_24 = re.compile(r"(\d{2}):(\d{2})")
_TIME_12 = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?", re.IGNORECASE)


@dataclass(frozen=True)
class Issue:
    row_number: int
    rule: str
    detail: str
    row_data: dict[str, str]


@dataclass(frozen=True)
class Customer:
    name: str
    contact: Contact


@dataclass(frozen=True)
class Booking:
    ref: str
    customer_id: UUID
    space_id: UUID
    start: datetime
    end: datetime
    label: str


@dataclass(frozen=True)
class Gym:
    """What a booking row is checked against."""

    zone: ZoneInfo
    courts: dict[str, UUID]  # by lowercase name
    customers: dict[Contact, UUID]


def clean_contact(text: str) -> Contact | None:
    text = text.strip()
    if "@" in text:
        email = text.lower()
        return ("email", email) if _EMAIL.fullmatch(email) else None
    if not _PHONE.fullmatch(text):
        return None
    digits = re.sub(r"\D", "", text)
    if text.startswith("+") and not digits.startswith("1"):
        return ("phone", digits) if 8 <= len(digits) <= 15 else None
    if len(digits) == 11 and digits[0] == "1":
        digits = digits[1:]
    # A US area code never starts with 0 or 1.
    return ("phone", "1" + digits) if len(digits) == 10 and digits[0] not in "01" else None


def read_date(text: str) -> date | None:
    """2027-04-06 or 4/6/2027 (month first). A two digit year is not guessed."""
    if match := _ISO_DATE.fullmatch(text):
        year, month, day = match.groups()
    elif match := _US_DATE.fullmatch(text):
        month, day, year = match.groups()
    else:
        return None
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def read_time(text: str) -> int | None:
    """Minutes after midnight, from 18:00 or 6pm. 7:00 could be either, so it is refused."""
    if match := _TIME_24.fullmatch(text):
        hour, minute = int(match[1]), int(match[2])
        total = hour * 60 + minute
        return total if minute < 60 and total <= MINUTES_IN_DAY else None
    if match := _TIME_12.fullmatch(text):
        hour, minute = int(match[1]), int(match[2] or 0)
        if not 1 <= hour <= 12 or minute >= 60:
            return None
        return (hour % 12 + (12 if match[3].lower() == "p" else 0)) * 60 + minute
    return None


class _Problems:
    """Collects every rule a row breaks, at most once each."""

    def __init__(self, row: Row) -> None:
        self._row = row
        self._found: dict[str, list[str]] = {}

    def add(self, rule: str, detail: str) -> None:
        self._found.setdefault(rule, []).append(detail)

    def issues(self) -> list[Issue]:
        return [
            Issue(self._row.number, rule, " ".join(details), self._row.cells)
            for rule, details in self._found.items()
        ]


SHIFTED = "This row has more cells than the header. A comma inside a cell needs quotes around it."


def check_customer(row: Row) -> Customer | list[Issue]:
    problems = _Problems(row)
    if row.shifted:
        problems.add("missing_value", SHIFTED)
        return problems.issues()
    name, email, phone = row.get("name"), row.get("email"), row.get("phone")
    if not name:
        problems.add("missing_value", "The name is empty.")
    contact = None
    if not email and not phone:
        problems.add("missing_value", "There is no email or phone.")
    else:
        contact = clean_contact(email or phone)
        if contact is None or (email and contact[0] != "email"):
            problems.add("bad_contact", f"This {'email' if email else 'phone'} cannot be right.")
    if (issues := problems.issues()) or contact is None:
        return issues
    return Customer(name, contact)


def check_booking(row: Row, gym: Gym) -> Booking | list[Issue]:
    problems = _Problems(row)
    if row.shifted:
        problems.add("missing_value", SHIFTED)
        return problems.issues()
    for column in row.cells:
        if not row.get(column):
            problems.add("missing_value", f"The {column.replace('_', ' ')} is empty.")

    customer_id = None
    if text := row.get("customer_contact"):
        contact = clean_contact(text)
        if contact is None:
            problems.add("bad_contact", "This email or phone cannot be right.")
        else:
            customer_id = gym.customers.get(contact)
            if customer_id is None:
                problems.add("unknown_customer", "No customer in FrontDesk has this contact.")

    space_id = None
    if text := row.get("court"):
        space_id = gym.courts.get(text.lower())
        if space_id is None:
            problems.add("unknown_court", "The gym has no court with this name.")

    times = _read_times(row, gym.zone, problems)

    issues = problems.issues()
    if issues or customer_id is None or space_id is None or times is None:
        return issues
    return Booking(row.get("booking_id"), customer_id, space_id, *times, row.get("label"))


def _read_times(row: Row, zone: ZoneInfo, problems: _Problems) -> tuple[datetime, datetime] | None:
    day = read_date(row.get("date"))
    if day is None and row.get("date"):
        problems.add("bad_date", "This date does not exist or cannot be read.")
    minutes = {}
    for column in ("start", "end"):
        minutes[column] = read_time(row.get(column))
        if minutes[column] is None and row.get(column):
            problems.add(
                "bad_date", f"The {column} time cannot be read. Write it like 18:00 or 6:00 PM."
            )
    start, end = minutes["start"], minutes["end"]
    if start is None or end is None:
        return None
    if end <= start:
        problems.add("end_before_start", "The booking ends before it starts.")
        return None
    if day is None:
        return None
    try:
        return to_utc(day, start, zone), to_utc(day, end, zone)
    except (TimeDoesNotExist, OverflowError):
        problems.add("bad_date", "The clocks skip this time on this day.")
        return None
