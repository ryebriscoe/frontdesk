"""Reads one gym's price rules. Row security picks the gym."""

import psycopg

from app.pricing.price import Discount, PriceRules, Rate


def load_price_rules(conn: psycopg.Connection) -> PriceRules:
    venue = conn.execute("SELECT allow_discount_stacking FROM venues").fetchone()
    assert venue is not None
    return PriceRules(
        rates=[
            Rate(*row)
            for row in conn.execute(
                "SELECT space_id, weekday, start_minute, end_minute, cents_per_hour "
                "FROM rates ORDER BY space_id, weekday, start_minute"
            )
        ],
        discounts=[
            Discount(*row)
            for row in conn.execute(
                "SELECT name, min_sessions, percent, amount_cents FROM discounts "
                "WHERE is_active ORDER BY name, id"
            )
        ],
        allow_stacking=venue[0],
    )
