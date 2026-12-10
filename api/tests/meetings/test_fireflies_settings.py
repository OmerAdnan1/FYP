"""The Fireflies key is read from the environment and never shown when settings are printed."""

import pytest

from app.config import Settings

FAKE_KEY = "test-key-not-real"


def test_fireflies_key_is_never_in_settings_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FIREFLIES_API_KEY", FAKE_KEY)

    settings = Settings(_env_file=None)

    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in str(settings)
    assert FAKE_KEY not in str(settings.model_dump())
    # The Fireflies client unwraps it on purpose when it sends a request.
    assert settings.fireflies_api_key is not None
    assert settings.fireflies_api_key.get_secret_value() == FAKE_KEY


def test_fireflies_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FIREFLIES_API_KEY", raising=False)
    monkeypatch.delenv("FIREFLIES_API_URL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.fireflies_api_key is None
    assert settings.fireflies_api_url == "https://api.fireflies.ai/graphql"
