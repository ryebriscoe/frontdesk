from alembic import op


def run_sql(sql: str) -> None:
    """Run plain SQL exactly as written. SQLAlchemy would read `:name` and `%` as parameters."""
    cursor = op.get_bind().connection.cursor()
    cursor.execute(sql)
    cursor.close()
