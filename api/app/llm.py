"""The model backend for engine calls, chosen from settings.

`USE_FAKES=true` (the default, and always in tests): FakeLLM, no network. Otherwise an
OpenAI-compatible endpoint (GPT through Puter by default; see `Settings.llm_base_url`).
`USE_REAL_MODEL=true` calls the real model even with fakes on, so suggestions and Generate
can be tried with a real model before Memory and the claim checker exist (billed).
Build one per run: each instance counts the tokens of its own run (plan D13).
"""

from app.config import Settings, get_settings
from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.llm import LLM, OpenAICompatibleLLM, make_client


class LlmNotConfigured(Exception):
    """Real model calls are on (USE_FAKES=false or USE_REAL_MODEL=true) but LLM_API_KEY is
    not set."""


def build_llm(settings: Settings) -> LLM:
    if settings.use_fakes and not settings.use_real_model:
        return FakeLLM()
    if settings.llm_api_key is None:
        raise LlmNotConfigured(
            "Set LLM_API_KEY (for Puter: an auth token), or use the fake model "
            "(USE_FAKES=true and USE_REAL_MODEL=false)."
        )
    client = make_client(
        base_url=settings.llm_base_url, api_key=settings.llm_api_key.get_secret_value()
    )
    return OpenAICompatibleLLM(client, model=settings.llm_model)


def get_llm() -> LLM:
    return build_llm(get_settings())
