import pytest

from tests.db_guard import UnsafeTestDatabase, check_test_database_url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://frontdesk_app:pw@localhost:5432/frontdesk_test",
        "postgresql://frontdesk_app:pw@127.0.0.1:5432/frontdesk_test",
        "postgresql://frontdesk_app:pw@db:5432/frontdesk_test",
    ],
)
def test_accepts_local_test_databases(url: str) -> None:
    assert check_test_database_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        None,
        "",
        "postgresql://app:pw@ep-cool-name-123456.us-west-2.aws.neon.tech/neondb",
        "postgresql://app:pw@ep-cool-name-123456.us-west-2.aws.neon.tech/frontdesk_test",
        "postgresql://frontdesk_app:pw@localhost:5432/frontdesk",
    ],
)
def test_refuses_anything_else(url: str | None) -> None:
    with pytest.raises(UnsafeTestDatabase):
        check_test_database_url(url)
