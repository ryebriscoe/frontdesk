"""Runs the migrations as frontdesk_owner, using MIGRATION_DATABASE_URL."""

import os

from alembic import context
from sqlalchemy import create_engine, make_url, pool

url = make_url(os.environ["MIGRATION_DATABASE_URL"]).set(drivername="postgresql+psycopg")

with create_engine(url, poolclass=pool.NullPool).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
