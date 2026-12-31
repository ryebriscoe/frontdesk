import os

import psycopg
from alembic import command

from tests.conftest import ALEMBIC


def tables() -> set[str]:
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as conn:
        rows = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        return {name for (name,) in rows}


def test_migrations_go_down_and_back_up() -> None:
    before = tables()
    assert len(before - {"alembic_version"}) == 23

    command.downgrade(ALEMBIC, "base")
    assert tables() == {"alembic_version"}

    command.upgrade(ALEMBIC, "head")
    assert tables() == before
