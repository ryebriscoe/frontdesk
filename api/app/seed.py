"""Wipes every gym, then loads the sample gym. For local and Neon dev only.

    python -m app.seed
    python -m app.seed --wipe-neon-dev ep-the-dev-address.us-east-2.aws.neon.tech

The live database gets the sample gym from `app.template`, which never deletes.
"""

import argparse
from urllib.parse import urlsplit

import psycopg

from app.db import describe_target
from app.settings import get_settings
from app.template import load_template


class NotSafeToWipe(Exception):
    pass


def check_safe_to_wipe(url: str, neon_dev_host: str | None) -> None:
    """Local databases are fine. Anywhere else must be named exactly, on purpose."""
    host = urlsplit(url).hostname
    if describe_target(url) == "local" or (neon_dev_host and host == neon_dev_host):
        return
    raise NotSafeToWipe(
        "This would delete every gym in a database that is not on this computer. "
        "If it is the Neon dev branch, add --wipe-neon-dev and its address. "
        "Never do this to the live database."
    )


def wipe_and_seed(url: str, neon_dev_host: str | None = None) -> None:
    check_safe_to_wipe(url, neon_dev_host)
    with psycopg.connect(url) as conn:
        conn.execute("DELETE FROM venues")  # everything a gym owns goes with it
        conn.execute("DELETE FROM rate_limits")
        load_template(conn)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wipe-neon-dev", metavar="ADDRESS")
    args = parser.parse_args()
    url = get_settings().setup_database_url
    if not url:
        raise SystemExit("SETUP_DATABASE_URL is not set. See .env.example.")
    try:
        wipe_and_seed(url, args.wipe_neon_dev)
    except NotSafeToWipe as problem:
        raise SystemExit(f"Refused: {problem}") from None
    print(f"Wiped and seeded the {describe_target(url)} database.")


if __name__ == "__main__":
    main()
