"""Tests for the kill switch. Run from api/: uv run pytest ../infra/kill_switch"""

from typing import Any

import handler
import pytest


class FakeLambda:
    class exceptions:
        class ResourceNotFoundException(Exception):
            pass

    def __init__(self, existing: set[str]) -> None:
        self.existing = existing
        self.calls: list[tuple[str, int]] = []

    def put_function_concurrency(
        self, FunctionName: str, ReservedConcurrentExecutions: int
    ) -> None:
        if FunctionName not in self.existing:
            raise self.exceptions.ResourceNotFoundException(FunctionName)
        self.calls.append((FunctionName, ReservedConcurrentExecutions))


def test_sets_every_existing_function_to_zero() -> None:
    client = FakeLambda({"frontdesk-api", "frontdesk-worker"})
    results = handler.stop_functions(client, ["frontdesk-api", "frontdesk-worker"])
    assert client.calls == [("frontdesk-api", 0), ("frontdesk-worker", 0)]
    assert results == {"frontdesk-api": "stopped", "frontdesk-worker": "stopped"}


def test_a_missing_function_does_not_stop_the_others() -> None:
    client = FakeLambda({"frontdesk-worker"})
    results = handler.stop_functions(client, ["frontdesk-api", "frontdesk-worker"])
    assert client.calls == [("frontdesk-worker", 0)]
    assert results == {"frontdesk-api": "not found", "frontdesk-worker": "stopped"}


def test_handler_reads_names_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    client = FakeLambda({"frontdesk-api"})
    monkeypatch.setattr(handler, "_lambda_client", lambda: client)
    monkeypatch.setenv("FUNCTION_NAMES", " frontdesk-api , ,frontdesk-worker")
    results: Any = handler.handler({"Records": []}, None)
    assert results == {"frontdesk-api": "stopped", "frontdesk-worker": "not found"}


def test_other_errors_are_not_swallowed() -> None:
    class Broken(FakeLambda):
        def put_function_concurrency(
            self, FunctionName: str, ReservedConcurrentExecutions: int
        ) -> None:
            raise RuntimeError("access denied")

    with pytest.raises(RuntimeError):
        handler.stop_functions(Broken(set()), ["frontdesk-api"])
