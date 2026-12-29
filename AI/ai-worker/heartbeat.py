"""Tells the API that the worker is running, with a short message in Redis every few seconds.

It has a thread of its own, so a long comparison does not look like a stopped worker."""

import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import redis

from analysis_result import model_version

KEY = "wcmm:worker"  # must match KEY in API/main-api/src/worker/worker.service.ts
EVERY_SEC = 5


def beat(connection: redis.Redis, weights: Path) -> None:
    """Without an end date, so that the API can still say when a stopped worker was last seen."""
    seen = datetime.now(UTC).isoformat(timespec="milliseconds")
    connection.set(KEY, json.dumps({"seenAt": seen, "modelVersion": model_version(weights) if weights.exists() else None}))


def keep_beating(connection: redis.Redis, weights: Path) -> None:
    while True:
        try:
            beat(connection, weights)
        except redis.RedisError as error:
            print(f"No sign of life sent: {error}.")
        time.sleep(EVERY_SEC)


def start_heartbeat(connection: redis.Redis, weights: Path) -> None:
    threading.Thread(target=keep_beating, args=(connection, weights), daemon=True).start()
