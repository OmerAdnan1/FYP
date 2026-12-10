"""The Fireflies client, its fake twin and the converter. No test touches the network."""

import json
import logging
from datetime import UTC, datetime

import httpx2
import pytest
from pydantic import SecretStr

from app.config import REPO_ROOT, Settings
from app.meetings.fireflies import (
    FakeFirefliesClient,
    FirefliesClient,
    FirefliesError,
    get_fireflies_client,
    to_common_transcript,
)

FIXTURES = REPO_ROOT / "seed" / "meetings" / "fireflies"
FAKE_KEY = "test-key-not-real"


def _raw(meeting_id: str) -> dict:
    return json.loads((FIXTURES / f"{meeting_id}.json").read_text())


def _client(handler, key: str | None = FAKE_KEY) -> FirefliesClient:
    return FirefliesClient(
        api_url="https://fireflies.test/graphql",
        api_key=SecretStr(key) if key else None,
        transport=httpx2.MockTransport(handler),
        retry_wait_seconds=0,
    )


# --- converter ----------------------------------------------------------------------------


def test_fireflies_sentences_become_segments_in_ms() -> None:
    transcript = to_common_transcript(_raw("ff-alpha-beta-onboarding")).transcript

    assert transcript.title == "Alpha and Beta onboarding call"
    assert transcript.held_at == datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    assert len(transcript.segments) == 7
    first = transcript.segments[0]
    assert (first.speaker_label, first.start_ms, first.end_ms) == ("Sara Khan", 2100, 7800)
    assert [(p.name, p.email) for p in transcript.participants] == [
        ("Sara Khan", "sara@alpha.example"),
        ("Bilal Ahmed", "bilal@beta.example"),
        ("Nadia Malik", "nadia@beta.example"),
    ]


def test_blank_sentences_are_skipped_and_unnamed_speakers_labelled() -> None:
    raw = _raw("ff-alpha-beta-pricing")
    raw["sentences"][0]["text"] = "   "
    raw["sentences"][1]["speaker_name"] = None

    transcript = to_common_transcript(raw).transcript

    assert len(transcript.segments) == 2
    assert transcript.segments[0].speaker_label == "Unknown speaker"


@pytest.mark.parametrize(
    "action_items",
    [
        "Send the training schedule\n\nConfirm the support contact\n",
        ["Send the training schedule", "Confirm the support contact"],
    ],
    ids=["newline_string", "list"],
)
def test_summary_is_kept_as_reference_notes(action_items: str | list[str]) -> None:
    raw = _raw("ff-alpha-beta-onboarding")
    raw["summary"]["action_items"] = action_items

    notes = to_common_transcript(raw).notes

    assert notes.overview.startswith("Alpha and Beta agreed")
    assert notes.action_items == ["Send the training schedule", "Confirm the support contact"]


def test_transcript_without_sentences_is_refused() -> None:
    raw = _raw("ff-alpha-beta-pricing")
    raw["sentences"] = []

    with pytest.raises(FirefliesError) as error:
        to_common_transcript(raw)

    assert (error.value.code, error.value.retry) == ("fireflies_empty_transcript", False)


# --- real client against a pretend Fireflies -------------------------------------------------


def test_list_recent_sends_the_key_and_reads_meetings() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.headers["Authorization"] == f"Bearer {FAKE_KEY}"
        assert json.loads(request.content)["variables"] == {"limit": 10}
        raw = _raw("ff-alpha-beta-pricing")
        listed = {key: raw[key] for key in ("id", "title", "date", "participants")}
        return httpx2.Response(200, json={"data": {"transcripts": [listed]}})

    meetings = _client(handler).list_recent(10)

    assert [(m.fireflies_id, m.title) for m in meetings] == [
        ("ff-alpha-beta-pricing", "Alpha and Beta pricing review")
    ]
    assert meetings[0].participants == ["omar@alpha.example", "bilal@beta.example"]


def test_get_transcript_converts_the_answer() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert json.loads(request.content)["variables"] == {"id": "ff-alpha-beta-pricing"}
        return httpx2.Response(200, json={"data": {"transcript": _raw("ff-alpha-beta-pricing")}})

    result = _client(handler).get_transcript("ff-alpha-beta-pricing")

    assert len(result.transcript.segments) == 3


@pytest.mark.parametrize("failure", ["timeout", "server_error", "rate_limited"])
def test_fireflies_call_retries_at_most_twice(failure: str) -> None:
    calls = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        if failure == "timeout":
            raise httpx2.ReadTimeout("timed out", request=request)
        return httpx2.Response(503 if failure == "server_error" else 429)

    with pytest.raises(FirefliesError) as error:
        _client(handler).list_recent(10)

    assert len(calls) == 3  # the first try and at most 2 retries (rule 7)
    assert (error.value.code, error.value.retry) == ("fireflies_unavailable", True)


@pytest.mark.parametrize("status", [401, 403])
def test_rejected_key_is_not_retried(status: int) -> None:
    calls = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return httpx2.Response(status)

    with pytest.raises(FirefliesError) as error:
        _client(handler).list_recent(10)

    assert len(calls) == 1
    assert (error.value.code, error.value.retry) == ("fireflies_rejected_key", False)


def test_unknown_meeting_is_not_found() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        body = {"data": None, "errors": [{"code": "object_not_found", "message": "Not found"}]}
        return httpx2.Response(200, json=body)

    with pytest.raises(FirefliesError) as error:
        _client(handler).get_transcript("ff-missing")

    assert (error.value.code, error.value.retry) == ("fireflies_not_found", False)


@pytest.mark.parametrize(
    "answer",
    [
        httpx2.Response(200, text="<html>Down for maintenance</html>"),
        httpx2.Response(200, json=["not", "an", "object"]),
        httpx2.Response(
            200,
            json={"data": {"transcripts": [{"id": "ff-1", "title": "Call", "date": None}]}},
        ),
        httpx2.Response(200, json={"data": {"transcripts": [{"title": "No id"}]}}),
    ],
    ids=["not-json", "not-an-object", "no-date", "no-id"],
)
def test_unreadable_list_is_a_fireflies_error(answer: httpx2.Response) -> None:
    with pytest.raises(FirefliesError) as error:
        _client(lambda request: answer).list_recent(10)

    assert (error.value.code, error.value.retry) == ("fireflies_error", False)


def test_unreadable_transcript_answer_is_a_fireflies_error() -> None:
    answer = httpx2.Response(200, text="<html>Down for maintenance</html>")

    with pytest.raises(FirefliesError) as error:
        _client(lambda request: answer).get_transcript("ff-alpha-beta-pricing")

    assert (error.value.code, error.value.retry) == ("fireflies_error", False)


@pytest.mark.parametrize(
    "summary",
    ["just a string", {"overview": 42, "action_items": [None, 7, "Send the schedule"]}],
    ids=["string", "odd-fields"],
)
def test_odd_summary_keeps_the_transcript(summary) -> None:
    raw = _raw("ff-alpha-beta-pricing") | {"summary": summary}

    fetched = to_common_transcript(raw)

    assert len(fetched.transcript.segments) == len(raw["sentences"])
    # Fireflies' notes are reference only: what can't be read is dropped, not fatal.
    assert fetched.notes.overview is None
    expected_items = ["Send the schedule"] if isinstance(summary, dict) else []
    assert fetched.notes.action_items == expected_items


def test_missing_key_gives_not_configured() -> None:
    calls = []

    with pytest.raises(FirefliesError) as error:
        _client(lambda request: calls.append(request), key=None).list_recent(10)

    assert calls == []
    assert (error.value.code, error.value.retry) == ("fireflies_not_configured", False)


def test_key_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(503)

    with pytest.raises(FirefliesError):
        _client(handler).list_recent(10)

    assert caplog.records  # the failure was logged…
    assert FAKE_KEY not in caplog.text  # …without the key


# --- fake client and choosing one ---------------------------------------------------------------


def test_fake_client_returns_fixture_meetings() -> None:
    fake = FakeFirefliesClient()

    listed = fake.list_recent(10)

    assert [m.fireflies_id for m in listed] == ["ff-alpha-beta-pricing", "ff-alpha-beta-onboarding"]
    assert len(fake.get_transcript("ff-alpha-beta-onboarding").transcript.segments) == 7
    with pytest.raises(FirefliesError) as error:
        fake.get_transcript("ff-missing")
    assert error.value.code == "fireflies_not_found"


@pytest.mark.parametrize(
    ("use_fakes", "kind"), [(True, FakeFirefliesClient), (False, FirefliesClient)]
)
def test_get_fireflies_client_follows_use_fakes(use_fakes: bool, kind: type) -> None:
    settings = Settings(_env_file=None, use_fakes=use_fakes)

    assert isinstance(get_fireflies_client(settings), kind)
