import json
import logging
from types import SimpleNamespace

import httpx2
import openai
import pytest
from pydantic import BaseModel

from quorum_engine.llm import (
    MAX_RETRIES,
    TIMEOUT_SECONDS,
    ModelRefused,
    ModelTimeout,
    ModelUnavailable,
    OpenAICompatibleLLM,
    make_client,
)

SECRET_TEXT = "Alpha's confidential onboarding plan"
REQUEST = httpx2.Request("POST", "https://api.example.test/v1/chat/completions")


class Answer(BaseModel):
    title: str
    count: int


def completion(content: str | None, *, finish_reason="stop", refusal=None):
    message = SimpleNamespace(content=content, refusal=refusal)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)],
        usage=SimpleNamespace(prompt_tokens=120, completion_tokens=30),
    )


class FakeClient:
    """Stands in for openai.OpenAI: records the request, returns or raises what it is given."""

    def __init__(self, result):
        self.result = result
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append(request)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def llm_with(result) -> tuple[OpenAICompatibleLLM, FakeClient]:
    client = FakeClient(result)
    return OpenAICompatibleLLM(client, model="gpt-test"), client


def test_the_answer_is_parsed_into_the_schema():
    llm, client = llm_with(completion(json.dumps({"title": "Onboarding", "count": 3})))

    answer = llm.complete_json("system rules", "user text", Answer)

    assert answer == Answer(title="Onboarding", count=3)
    request = client.requests[0]
    assert request["model"] == "gpt-test"
    assert [m["role"] for m in request["messages"]] == ["system", "user"]
    assert request["messages"][1]["content"] == "user text"
    assert request["response_format"]["type"] == "json_schema"
    # The schema is in the prompt too, for endpoints that ignore response_format.
    assert '"count"' in request["messages"][0]["content"]


def test_tokens_are_counted():
    llm, _ = llm_with(completion(json.dumps({"title": "x", "count": 1})))

    llm.complete_json("s", "u", Answer)
    llm.complete_json("s", "u", Answer)

    assert llm.tokens == {"prompt": 240, "completion": 60}


@pytest.mark.parametrize(
    "result",
    [
        completion(None, refusal="I can't help with that."),
        completion('{"title": "cut off', finish_reason="length"),
        completion("not json at all"),
        completion(json.dumps({"title": "x"})),  # missing a field
        completion(None),
    ],
)
def test_refusals_and_unusable_output_raise_model_refused(result):
    llm, _ = llm_with(result)

    with pytest.raises(ModelRefused):
        llm.complete_json("s", "u", Answer)


def test_a_timeout_after_the_sdk_retries_raises_model_timeout():
    llm, _ = llm_with(openai.APITimeoutError(request=REQUEST))

    with pytest.raises(ModelTimeout):
        llm.complete_json("s", "u", Answer)


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=REQUEST),
        openai.APIStatusError(
            "unauthorized", response=httpx2.Response(401, request=REQUEST), body=None
        ),
    ],
)
def test_connection_and_status_errors_raise_model_unavailable(error):
    llm, _ = llm_with(error)

    with pytest.raises(ModelUnavailable):
        llm.complete_json("s", "u", Answer)


def test_the_client_uses_the_rule_7_limits():
    client = make_client(base_url="https://api.example.test/v1/", api_key="test-key")

    assert client.timeout == TIMEOUT_SECONDS == 60
    assert client.max_retries == MAX_RETRIES == 2
    assert str(client.base_url) == "https://api.example.test/v1/"


def test_logs_hold_no_prompt_or_answer_text(caplog):
    llm, _ = llm_with(completion(json.dumps({"title": SECRET_TEXT, "count": 1})))

    with caplog.at_level(logging.DEBUG, logger="quorum_engine"):
        llm.complete_json(f"rules {SECRET_TEXT}", f"user {SECRET_TEXT}", Answer)

    assert caplog.records  # the call is logged...
    assert all(SECRET_TEXT not in record.getMessage() for record in caplog.records)  # ...bare


def test_images_go_in_the_user_message_as_png_data_urls():
    llm, client = llm_with(completion(json.dumps({"title": "Page", "count": 1})))

    answer = llm.complete_json_with_images("rules", "Transcribe page 1.", [b"PNG-1"], Answer)

    assert answer == Answer(title="Page", count=1)
    system, user = client.requests[0]["messages"]
    assert '"count"' in system["content"]
    assert user["content"] == [
        {"type": "text", "text": "Transcribe page 1."},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,UE5HLTE="}},
    ]
    assert llm.tokens == {"prompt": 120, "completion": 30}


def test_image_calls_map_errors_and_log_no_text(caplog):
    llm, _ = llm_with(openai.APITimeoutError(request=REQUEST))
    with pytest.raises(ModelTimeout):
        llm.complete_json_with_images("s", "u", [b"x"], Answer)

    llm, _ = llm_with(completion(json.dumps({"title": SECRET_TEXT, "count": 1})))
    with caplog.at_level(logging.DEBUG, logger="quorum_engine"):
        llm.complete_json_with_images("s", f"user {SECRET_TEXT}", [b"x"], Answer)
    assert caplog.records
    assert all(SECRET_TEXT not in record.getMessage() for record in caplog.records)


def test_an_answer_with_no_choices_is_model_refused():
    llm, _ = llm_with(SimpleNamespace(choices=[], usage=None))

    with pytest.raises(ModelRefused):
        llm.complete_json("s", "u", Answer)
