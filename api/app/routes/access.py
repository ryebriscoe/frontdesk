"""Who is asking, and which gym they get."""

from uuid import UUID

from app.errors import not_found
from app.settings import get_settings
from app.template import TEMPLATE_ID


def demo_is_open() -> None:
    """Until 1.13, the live API answers only /api/health (DESIGN 17)."""
    if not get_settings().public_demo:
        raise not_found()


def current_venue() -> UUID:
    """The gym for this request. Never taken from the URL or the body (BACKEND-SCHEMA 4).

    Task 1.13 finds the visitor's own copy from their cookie. Until then there is
    only the sample gym, and only on a computer running FrontDesk locally.
    """
    return TEMPLATE_ID
