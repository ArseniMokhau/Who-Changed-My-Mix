"""The sign of life, with a stand-in for Redis."""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

import pytest
import redis

import heartbeat


class FakeRedis:
    def __init__(self, failures: int = 0) -> None:
        self.failures = failures
        self.values: dict[str, str] = {}
        self.written = threading.Event()

    def set(self, key: str, value: str) -> None:
        if self.failures:
            self.failures -= 1
            raise redis.ConnectionError("offline")
        self.values[key] = value
        self.written.set()


def test_says_when_and_with_which_model(tmp_path: Path) -> None:
    weights = tmp_path / "model.pt"
    weights.touch()
    connection = FakeRedis()

    heartbeat.beat(connection, weights)

    said = json.loads(connection.values[heartbeat.KEY])
    assert abs((datetime.now(UTC) - datetime.fromisoformat(said["seenAt"])).total_seconds()) < 5
    assert said["modelVersion"].startswith("model.pt@")


def test_a_worker_without_weights_is_alive_but_has_no_model(tmp_path: Path) -> None:
    connection = FakeRedis()

    heartbeat.beat(connection, tmp_path / "missing.pt")

    assert json.loads(connection.values[heartbeat.KEY])["modelVersion"] is None


def test_goes_on_after_redis_was_away(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(heartbeat, "EVERY_SEC", 0.01)
    connection = FakeRedis(failures=2)

    heartbeat.start_heartbeat(connection, tmp_path / "missing.pt")

    assert connection.written.wait(timeout=5)
