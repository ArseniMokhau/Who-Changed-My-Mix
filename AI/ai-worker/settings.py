"""Where the worker finds Redis and the API. Defaults fit a console run next to API/docker-compose.yml."""

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    redis_host: str
    redis_port: int
    webhook_url: str


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    raw_port = env.get("REDIS_PORT") or "6379"
    if not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
        raise ValueError(f"REDIS_PORT must be a whole number from 1 to 65535, got {raw_port!r}.")
    api_url = (env.get("API_URL") or "http://localhost:3000").rstrip("/")
    return Settings(
        redis_host=env.get("REDIS_HOST") or "localhost",
        redis_port=int(raw_port),
        webhook_url=f"{api_url}/audio/webhook/ai-result",
    )
