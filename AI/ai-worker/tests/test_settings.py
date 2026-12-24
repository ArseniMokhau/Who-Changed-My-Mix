import pytest

from settings import MODELS, load_settings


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


def test_model_v3_is_the_default_and_the_older_ones_stay_available() -> None:
    assert load_settings({}).weights == MODELS["v3"]
    for version in ("v1", "v2"):
        assert load_settings({"MODEL_VERSION": version}).weights == MODELS[version]


def test_rejects_an_unknown_model() -> None:
    with pytest.raises(ValueError, match="MODEL_VERSION"):
        load_settings({"MODEL_VERSION": "v4"})


def test_comparisons_use_the_stems_unless_switched_off() -> None:
    assert load_settings({}).with_stems
    assert load_settings({}).comparisons_url == "http://localhost:3000/api/comparisons"
    assert not load_settings({"COMPARE_STEMS": "false"}).with_stems
    with pytest.raises(ValueError, match="COMPARE_STEMS"):
        load_settings({"COMPARE_STEMS": "no"})
