"""The one door to language models (plan D8, report rule 7).

Every engine component asks for structured output through `LLM.complete_json`. Backends
(Fake, Ollama, OpenAI) implement it and set the 60 s timeout and 2 retries on their SDK
client; nothing else calls a model SDK. Backends log ids, model names, times and token
counts only, never prompts or output (rule 8).

Interface to agree with M6 (plan phase 0): if M6 ships its own wrapper first, this file is
replaced by it.
"""

from typing import Protocol, TypeVar

from pydantic import BaseModel

TIMEOUT_SECONDS = 60
MAX_RETRIES = 2

Schema = TypeVar("Schema", bound=BaseModel)


class ModelTimeout(Exception):
    """The model did not answer in time after the retries (failure code `model_timeout`)."""


class ModelRefused(Exception):
    """The model refused, or its output did not fit the schema (failure code
    `model_refused`)."""


class LLM(Protocol):
    def complete_json(self, system: str, user: str, schema: type[Schema]) -> Schema:
        """The model's answer to `user` under `system`, parsed into `schema`."""
        ...
