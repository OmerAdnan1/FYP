"""The one door to language models (plan D8, report rule 7).

Every engine component asks for structured output through `LLM.complete_json` (or
`VisionLLM.complete_json_with_images` for scanned pages). Nothing else calls a model SDK.
Backends log the model, time taken and token counts only, never prompts, pictures or
output (rule 8).

`OpenAICompatibleLLM` speaks the OpenAI chat-completions protocol, which serves three
providers by changing the base URL:

    Puter (demo)   https://api.puter.com/puterai/openai/v1/   key: a Puter auth token
    OpenAI         https://api.openai.com/v1/                 key: an OpenAI key
    Ollama (local) http://localhost:11434/v1/                 key: any text

Interface to agree with M6 (plan phase 0): if M6 ships its own wrapper first, this file is
replaced by it.
"""

import base64
import json
import logging
import threading
import time
from typing import Any, Protocol

import openai
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60
MAX_RETRIES = 2


class ModelTimeout(Exception):
    """The model did not answer in time after the retries (failure code `model_timeout`)."""


class ModelRefused(Exception):
    """The model refused, stopped early, or its output did not fit the schema (failure
    code `model_refused`)."""


class ModelUnavailable(Exception):
    """The provider could not be reached or refused the request: a wrong key, no credit,
    rate limits (failure code `model_unavailable`)."""


class LLM(Protocol):
    def complete_json[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        """The model's answer to `user` under `system`, parsed into `schema`."""
        ...


class VisionLLM(Protocol):
    """A model that can also read pictures (scanned RFP pages, #46). Kept apart from `LLM`
    so text-only backends and fakes need not implement it."""

    def complete_json_with_images[T: BaseModel](
        self, system: str, user: str, images: list[bytes], schema: type[T]
    ) -> T:
        """Like `complete_json`, with PNG `images` added to the user message."""
        ...


def make_client(*, base_url: str, api_key: str) -> openai.OpenAI:
    """An SDK client with the rule 7 limits. The SDK retries timeouts, connection errors,
    429 and 5xx itself."""
    return openai.OpenAI(
        base_url=base_url, api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES
    )


class OpenAICompatibleLLM:
    def __init__(self, client: Any, *, model: str):
        self.client = client  # an openai.OpenAI from make_client (a fake in tests)
        self.model = model
        self.tokens = {"prompt": 0, "completion": 0}  # for the run record (plan D13)
        self._lock = threading.Lock()  # sections are written in parallel (plan D9)

    def complete_json[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        return self._complete(system, user, schema)

    def complete_json_with_images[T: BaseModel](
        self, system: str, user: str, images: list[bytes], schema: type[T]
    ) -> T:
        # The chat-completions format for pictures: content parts, each image a data URL.
        content = [{"type": "text", "text": user}]
        for image in images:
            url = "data:image/png;base64," + base64.b64encode(image).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": url}})
        return self._complete(system, content, schema)

    def _complete[T: BaseModel](self, system: str, user: str | list[dict], schema: type[T]) -> T:
        json_schema = schema.model_json_schema()
        # Stated in the prompt too: an endpoint that ignores response_format still knows
        # the shape, and the answer is always validated below.
        system_text = (
            f"{system}\n\nAnswer with one JSON object that matches this JSON schema:\n"
            f"{json.dumps(json_schema)}"
        )
        started = time.monotonic()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_text},
                    {"role": "user", "content": user},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": schema.__name__, "schema": json_schema},
                },
            )
        except openai.APITimeoutError as error:
            logger.warning("model %s timed out after retries", self.model)
            raise ModelTimeout(self.model) from error
        except (openai.APIConnectionError, openai.APIStatusError) as error:
            status = getattr(error, "status_code", None)
            logger.warning("model %s unavailable (status %s)", self.model, status)
            raise ModelUnavailable(f"{self.model}: status {status}") from error

        self._count(response, time.monotonic() - started)
        return _parse(response, schema, self.model)

    def _count(self, response: Any, seconds: float) -> None:
        usage = getattr(response, "usage", None)
        prompt = getattr(usage, "prompt_tokens", 0) or 0
        completion = getattr(usage, "completion_tokens", 0) or 0
        with self._lock:
            self.tokens["prompt"] += prompt
            self.tokens["completion"] += completion
        logger.info(
            "model %s answered in %.1f s (%d prompt, %d completion tokens)",
            self.model,
            seconds,
            prompt,
            completion,
        )


def _parse[T: BaseModel](response: Any, schema: type[T], model: str) -> T:
    if not response.choices:
        logger.warning("model %s gave no answer", model)
        raise ModelRefused(f"{model}: no answer")
    choice = response.choices[0]
    if choice.message.refusal:
        logger.warning("model %s refused", model)
        raise ModelRefused(f"{model}: refused")
    if choice.finish_reason == "length" or not choice.message.content:
        logger.warning("model %s gave no complete answer (%s)", model, choice.finish_reason)
        raise ModelRefused(f"{model}: incomplete answer")
    try:
        return schema.model_validate_json(choice.message.content)
    except ValidationError:
        logger.warning("model %s answer does not fit %s", model, schema.__name__)
        # The error lists offending values, which may be document text: don't chain it.
        raise ModelRefused(f"{model}: answer does not fit {schema.__name__}") from None
