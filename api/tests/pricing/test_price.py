"""Prices come only from the rules passed in. Every number here is made up by the test."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.pricing.price import Discount, MissingRate, PriceRules, Rate, price_offers
from app.schedule.swaps import Offer
from tests.schedule.courts import FULL, HALF_A, LA, at

TUE = date(2027, 1, 12)


def rate(cents: int, start: int = 480, end: int = 1320, weekday: int = 1) -> Rate:
    return Rate(FULL.id, weekday, start, end, cents)


def offers(count: int, start: float = 18, end: float = 20) -> list[Offer | None]:
    return [Offer(FULL.id, at(TUE + timedelta(weeks=n), start, end)) for n in range(count)]


def rules(*rates: Rate, discounts: tuple[Discount, ...] = (), stack: bool = False) -> PriceRules:
    return PriceRules(list(rates), list(discounts), stack)


def percent(value: str, name: str = "Long season", least: int = 1) -> Discount:
    return Discount(name, least, Decimal(value), None)


def amount(cents: int, name: str = "Loyal", least: int = 1) -> Discount:
    return Discount(name, least, None, cents)


def test_hours_times_rate() -> None:
    price = price_offers(offers(3), rules(rate(5000)), LA)
    assert price.session_cents == [10000, 10000, 10000]
    assert (price.subtotal_cents, price.discount_cents, price.total_cents) == (30000, 0, 30000)


def test_a_session_across_two_rates_pays_each_for_its_minutes() -> None:
    """5 to 7pm: one hour at 40.00, then one at 90.00."""
    two = rules(rate(4000, 480, 1080), rate(9000, 1080, 1320))
    assert price_offers(offers(1, 17, 19), two, LA).session_cents == [13000]


def test_rounding_is_half_up_once_per_session() -> None:
    """30 minutes at 45.01 is 22.505, so 22.51 each time, not 45.01 for two."""
    price = price_offers(offers(2, 18, 18.5), rules(rate(4501)), LA)
    assert price.session_cents == [2251, 2251]
    assert price.subtotal_cents == 4502


def test_two_rates_are_added_before_rounding() -> None:
    """15 minutes at 0.02 and 15 at 0.02 is 0.01, not 0.01 twice."""
    two = rules(rate(2, 480, 1095), rate(2, 1095, 1320))
    assert price_offers(offers(1, 18, 18.5), two, LA).session_cents == [1]


def test_a_percent_discount_rounds_half_up() -> None:
    price = price_offers(offers(1, 18, 19), rules(rate(1005), discounts=(percent("10"),)), LA)
    assert price.discount_cents == 101  # 100.5


@pytest.mark.parametrize(("sessions", "discount"), [(19, 0), (20, 20 * 200)])
def test_a_discount_needs_enough_sessions(sessions: int, discount: int) -> None:
    long = rules(rate(1000), discounts=(percent("10", least=20),))
    assert price_offers(offers(sessions), long, LA).discount_cents == discount


def test_only_the_largest_discount_unless_stacking_is_allowed() -> None:
    both = (percent("10"), amount(150))
    one = price_offers(offers(1), rules(rate(1000), discounts=both), LA)
    stacked = price_offers(offers(1), rules(rate(1000), discounts=both, stack=True), LA)
    assert one.discount_cents == 200
    assert stacked.discount_cents == 350


def test_a_discount_never_goes_below_zero() -> None:
    price = price_offers(offers(1), rules(rate(1000), discounts=(amount(999_999),)), LA)
    assert (price.discount_cents, price.total_cents) == (2000, 0)


def test_a_session_with_no_swap_is_left_out() -> None:
    price = price_offers([*offers(1), None], rules(rate(1000)), LA)
    assert price.session_cents == [2000, None]
    assert price.subtotal_cents == 2000


@pytest.mark.parametrize(
    "found",
    [
        (),
        (rate(1000, weekday=2),),  # another day
        (rate(1000, 480, 1140),),  # only the first hour
        (Rate(HALF_A.id, 1, 480, 1320, 1000),),  # another court
    ],
)
def test_a_missing_rate_is_never_guessed(found: tuple[Rate, ...]) -> None:
    with pytest.raises(MissingRate) as problem:
        price_offers(offers(1), rules(*found), LA)
    assert problem.value.message == "There is no rate for Tuesday, 6:00 PM to 8:00 PM."


def test_a_free_rate_is_a_price_and_not_a_missing_one() -> None:
    assert price_offers(offers(1), rules(rate(0)), LA).total_cents == 0


def test_the_steps_explain_the_total() -> None:
    price = price_offers(offers(20), rules(rate(1000), discounts=(percent("12.5"),)), LA)
    assert price.steps == [
        {"kind": "sessions", "sessions": 20, "minutes": 2400, "cents": 40000},
        {"kind": "discount", "name": "Long season", "percent": "12.5", "cents": -5000},
        {"kind": "total", "cents": 35000},
    ]
    assert price.rules["rates"] == [
        {"court_id": str(FULL.id), "weekday": 1, "start_minute": 480, "end_minute": 1320,
         "cents_per_hour": 1000}
    ]  # fmt: skip


@given(
    cents=st.integers(0, 50_000),
    count=st.integers(1, 40),
    half_hours=st.integers(1, 8),
    off=st.decimals("0.01", "100", places=2),
    fixed=st.integers(1, 100_000),
    stack=st.booleans(),
)
def test_totals_always_add_up(
    cents: int, count: int, half_hours: int, off: Decimal, fixed: int, stack: bool
) -> None:
    """Random rates give the matching price, so no price can be written in the code."""
    asked = offers(count, 14, 14 + half_hours / 2)
    found = rules(rate(cents), discounts=(percent(str(off)), amount(fixed)), stack=stack)
    price = price_offers(asked, found, LA)

    assert price.session_cents == [(cents * half_hours + 1) // 2] * count
    assert price.subtotal_cents == sum(c for c in price.session_cents if c is not None)
    assert price.total_cents == price.subtotal_cents - price.discount_cents
    assert 0 <= price.discount_cents <= price.subtotal_cents
    assert sum(s["cents"] for s in price.steps if s["kind"] != "total") == price.total_cents
