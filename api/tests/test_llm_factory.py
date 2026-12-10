"""Which model backend the API builds from its settings."""

import pytest

from app.config import Settings
from app.llm import LlmNotConfigured, build_llm
from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.llm import OpenAICompatibleLLM


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)  # never the developer's .env


def test_fakes_give_the_fake_model():
    assert isinstance(build_llm(settings(use_fakes=True, llm_api_key="unused")), FakeLLM)


def test_the_default_real_model_is_gpt_through_puter():
    llm = build_llm(settings(use_fakes=False, llm_api_key="puter-token"))

    assert isinstance(llm, OpenAICompatibleLLM)
    assert llm.model.startswith("gpt-")
    assert str(llm.client.base_url) == "https://api.puter.com/puterai/openai/v1/"
    assert llm.client.api_key == "puter-token"


def test_the_provider_and_model_come_from_settings():
    llm = build_llm(
        settings(
            use_fakes=False,
            llm_api_key="ollama",
            llm_base_url="http://localhost:11434/v1/",
            llm_model="llama3.2",
        )
    )

    assert llm.model == "llama3.2"
    assert str(llm.client.base_url) == "http://localhost:11434/v1/"


def test_real_calls_without_a_key_are_refused():
    with pytest.raises(LlmNotConfigured):
        build_llm(settings(use_fakes=False))


def test_the_key_is_not_shown_in_the_settings_repr():
    assert "puter-token" not in repr(settings(llm_api_key="puter-token"))


# --- local testing before M4/M5: the real model with fake Memory and checker ------------


def test_use_real_model_calls_puter_even_with_fakes_on():
    llm = build_llm(
        settings(use_fakes=True, use_real_model=True, dev_login=True, llm_api_key="puter-token")
    )

    assert isinstance(llm, OpenAICompatibleLLM)


def test_use_real_model_still_needs_a_key():
    with pytest.raises(LlmNotConfigured):
        build_llm(settings(use_fakes=True, use_real_model=True, dev_login=True))


def test_the_real_model_is_off_by_default():
    assert settings().use_real_model is False


def test_tests_never_use_the_real_model_whatever_the_env_says():
    from app.config import get_settings

    assert get_settings().use_real_model is False


def test_the_real_model_with_fake_sources_is_refused_outside_local_development():
    # The fake checker marks any cited claim Supported: never with a deployed app (rule 3).
    with pytest.raises(ValueError, match="USE_REAL_MODEL"):
        settings(use_fakes=True, use_real_model=True, dev_login=False)
