"""Temporary: proves a failing test blocks the merge (task 1.4). Never merged."""

from fastapi.testclient import TestClient


def test_health_says_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.json()["status"] == "broken on purpose"
