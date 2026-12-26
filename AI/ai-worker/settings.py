"""Where the worker finds Redis and the API. Defaults fit a console run next to API/docker-compose.yml."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

WEIGHTS_DIR = Path(__file__).parent / "weights"
MODELS = {
    "v1": WEIGHTS_DIR / "v1" / "mixauditor.pt",
    "v2": WEIGHTS_DIR / "v2" / "mixauditor-v2.pt",
    "v3": WEIGHTS_DIR / "v3" / "mixauditor-v3.pt",
}


@dataclass(frozen=True)
class Settings:
    redis_host: str
    redis_port: int
    webhook_url: str
    comparisons_url: str
    with_stems: bool
    weights: Path


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    raw_port = env.get("REDIS_PORT") or "6379"
    if not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
        raise ValueError(f"REDIS_PORT must be a whole number from 1 to 65535, got {raw_port!r}.")
    model = env.get("MODEL_VERSION") or "v3"
    if model not in MODELS:
        raise ValueError(f"MODEL_VERSION must be one of {', '.join(MODELS)}, got {model!r}.")
    stems = env.get("COMPARE_STEMS") or "true"
    if stems not in ("true", "false"):
        raise ValueError(f"COMPARE_STEMS must be true or false, got {stems!r}.")
    api_url = (env.get("API_URL") or "http://localhost:3000").rstrip("/")
    return Settings(
        redis_host=env.get("REDIS_HOST") or "localhost",
        redis_port=int(raw_port),
        webhook_url=f"{api_url}/audio/webhook/ai-result",
        comparisons_url=f"{api_url}/api/comparisons",
        with_stems=stems == "true",
        weights=MODELS[model],
    )
