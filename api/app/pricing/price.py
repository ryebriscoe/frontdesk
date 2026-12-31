"""Works out a price from the owner's rules (FR9, FR10, DESIGN 8).

The steps are here. Every number comes from the rules passed in, which come from
the database. Money is whole cents.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.schedule.localtime import MINUTES_IN_DAY
from app.schedule.swaps import Offer


@dataclass(frozen=True)
class Rate:
    """Cents per hour for one court, on one weekday, between two local times."""

    court_id: UUID
    weekday: int
    start_minute: int
    end_minute: int
    cents_per_hour: int


@dataclass(frozen=True)
class Discount:
    """Either a percent or a fixed amount, for requests with enough sessions."""

    name: str
    min_sessions: int
    percent: Decimal | None
    amount_cents: int | None

    def cents_off(self, subtotal: int) -> int:
        if self.percent is None:
            return min(self.amount_cents or 0, subtotal)
        off = Decimal(subtotal) * self.percent / 100
        return int(off.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class PriceRules:
    rates: list[Rate]
    discounts: list[Discount]
    allow_stacking: bool


@dataclass(frozen=True)
class Price:
    session_cents: list[int | None]  # one per offer. None was left out.
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    steps: list[dict[str, Any]]  # how the total was reached, for price_snapshots
    rules: dict[str, Any]  # a copy of the rules used, for price_snapshots


class MissingRate(Exception):
    """No rate covers some of a session, so the owner has to set one. Never guessed."""

    def __init__(self, start: datetime, end: datetime) -> None:
        self.message = f"There is no rate for {start:%A}, {_clock(start)} to {_clock(end)}."
        super().__init__(self.message)


def _clock(moment: datetime) -> str:
    return f"{moment:%I:%M %p}".lstrip("0")


def price_offers(offers: list[Offer | None], rules: PriceRules, zone: ZoneInfo) -> Price:
    """Base rates, then discounts. Sessions with no open time are left out."""
    used: dict[Rate, None] = {}  # keeps the order the rates were first used in
    session_cents = [
        _session_cents(offer, rules, zone, used) if offer else None for offer in offers
    ]
    priced = [cents for cents in session_cents if cents is not None]
    subtotal = sum(priced)

    applied = _discounts(rules, len(priced), subtotal)
    discount = sum(cents for _, cents in applied)
    total = subtotal - discount

    minutes = sum(_length(offer, zone) for offer in offers if offer)
    return Price(
        session_cents=session_cents,
        subtotal_cents=subtotal,
        discount_cents=discount,
        total_cents=total,
        steps=[
            {
                "kind": "sessions",
                "sessions": len(priced),
                "minutes": minutes,
                "cents": subtotal,
            },
            *(
                {
                    "kind": "discount",
                    "name": rule.name,
                    **({"percent": str(rule.percent)} if rule.percent is not None else {}),
                    "cents": -cents,
                }
                for rule, cents in applied
            ),
            {"kind": "total", "cents": total},
        ],
        rules=_copy(rules, list(used)),
    )


def _local(offer: Offer, zone: ZoneInfo) -> tuple[datetime, datetime]:
    return offer.session.start.astimezone(zone), offer.session.end.astimezone(zone)


def _minutes(offer: Offer, zone: ZoneInfo) -> tuple[int, int]:
    """Start and end by the local clock. Midnight at the end of the day is 1440."""
    start, end = _local(offer, zone)
    next_day = (end.date() - start.date()).days * MINUTES_IN_DAY
    return start.hour * 60 + start.minute, end.hour * 60 + end.minute + next_day


def _length(offer: Offer, zone: ZoneInfo) -> int:
    first, last = _minutes(offer, zone)
    return last - first


def _session_cents(offer: Offer, rules: PriceRules, zone: ZoneInfo, used: dict[Rate, None]) -> int:
    start, end = _local(offer, zone)
    first, last = _minutes(offer, zone)
    covered = 0
    cent_minutes = 0  # cents per hour times minutes, so nothing is rounded until the end
    for rate in rules.rates:
        minutes = min(last, rate.end_minute) - max(first, rate.start_minute)
        if rate.court_id == offer.court_id and rate.weekday == start.weekday() and minutes > 0:
            covered += minutes
            cent_minutes += rate.cents_per_hour * minutes
            used[rate] = None
    # The database refuses two rates for the same time, so this can only fall short.
    if covered < last - first:
        raise MissingRate(start, end)
    return (cent_minutes + 30) // 60  # half up


def _discounts(rules: PriceRules, sessions: int, subtotal: int) -> list[tuple[Discount, int]]:
    """The discounts that apply, with what each takes off. Never more than the subtotal."""
    found = [
        (rule, rule.cents_off(subtotal))
        for rule in rules.discounts
        if sessions >= rule.min_sessions
    ]
    found.sort(key=lambda item: (-item[1], item[0].name))
    if not rules.allow_stacking:
        return found[:1]
    left = subtotal
    applied = []
    for rule, cents in found:
        applied.append((rule, min(cents, left)))
        left -= applied[-1][1]
    return applied


def _copy(rules: PriceRules, used: list[Rate]) -> dict[str, Any]:
    return {
        "rates": [
            {
                "court_id": str(rate.court_id),
                "weekday": rate.weekday,
                "start_minute": rate.start_minute,
                "end_minute": rate.end_minute,
                "cents_per_hour": rate.cents_per_hour,
            }
            for rate in used
        ],
        "discounts": [
            {
                "name": rule.name,
                "min_sessions": rule.min_sessions,
                "percent": str(rule.percent) if rule.percent is not None else None,
                "amount_cents": rule.amount_cents,
            }
            for rule in rules.discounts
        ],
        "allow_discount_stacking": rules.allow_stacking,
    }
