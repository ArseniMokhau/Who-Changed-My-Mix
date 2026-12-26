"""Asks a local language model through Ollama. The model runs on this computer, so nothing leaves it."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

import requests

DEFAULT_MODEL = "qwen3.5:4b"  # the best on the tuning songs, see EXPERIMENTS.md, section 16


class LanguageModelError(RuntimeError):
    """The server cannot be reached, the model is not there, or its answer cannot be used."""


class UnusableAnswerError(LanguageModelError):
    """The model did answer, but too long or not in the asked form."""


@dataclass(frozen=True)
class LlmSettings:
    url: str
    model: str
    timeout_sec: float


@dataclass(frozen=True)
class Answer:
    text: str
    tokens_in: int
    tokens_out: int
    seconds: float


def load_llm_settings(env: Mapping[str, str] = os.environ) -> LlmSettings:
    raw = env.get("LLM_TIMEOUT_SEC") or "120"  # the first answer also loads the model, which takes a while
    if not raw.isdigit() or int(raw) < 1:
        raise ValueError(f"LLM_TIMEOUT_SEC must be a whole number of at least 1, got {raw!r}.")
    return LlmSettings((env.get("LLM_URL") or "http://127.0.0.1:11434").rstrip("/"), env.get("LLM_MODEL") or DEFAULT_MODEL, int(raw))


def ask(settings: LlmSettings, messages: list[dict[str, str]], schema: dict, temperature: float = 0.0, seed: int = 0,
        max_tokens: int = 800) -> Answer:
    """One answer as JSON in the shape of `schema`, which Ollama enforces while the model writes."""
    body = {"model": settings.model, "messages": messages, "format": schema, "stream": False, "keep_alive": "30m",
            "options": {"temperature": temperature, "seed": seed, "num_predict": max_tokens}}
    if settings.model.startswith("qwen"):
        body["think"] = False  # models without a thinking mode may refuse this field
    try:
        response = requests.post(f"{settings.url}/api/chat", json=body, timeout=settings.timeout_sec)
        result = response.json()
    except requests.RequestException as error:
        raise LanguageModelError(f"No answer from Ollama at {settings.url}: {error}") from error
    if "error" in result:
        raise LanguageModelError(f"Ollama: {result['error']}")
    if result.get("done_reason") == "length":
        raise UnusableAnswerError("The answer was too long and was cut off.")
    return Answer(result["message"]["content"], result.get("prompt_eval_count", 0), result.get("eval_count", 0),
                  result.get("total_duration", 0) / 1e9)
