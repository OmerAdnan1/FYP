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
