import pytest

from settings import load_settings


def test_defaults_to_the_local_services() -> None:
    settings = load_settings({})

    assert settings.redis_host == "localhost"
    assert settings.redis_port == 6379
    assert settings.webhook_url == "http://localhost:3000/audio/webhook/ai-result"


def test_reads_the_environment() -> None:
    settings = load_settings({"REDIS_HOST": "redis", "REDIS_PORT": "6380", "API_URL": "http://api:3000/"})

    assert settings.redis_host == "redis"
    assert settings.redis_port == 6380
    assert settings.webhook_url == "http://api:3000/audio/webhook/ai-result"


def test_rejects_an_invalid_port() -> None:
    with pytest.raises(ValueError, match="REDIS_PORT"):
        load_settings({"REDIS_PORT": "not-a-port"})
