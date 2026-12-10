"""Fireflies.ai: fetch finished meetings and turn them into the common transcript form.

The real client calls Fireflies' GraphQL API with the key from settings. The fake client reads
the synthetic meetings in `seed/meetings/fireflies/`, so tests and USE_FAKES=true never touch the
network. Rule 7: each call waits at most 60 s and is retried at most twice. Rule 8: logs carry
attempts, status codes and error codes, never the key or transcript text.
"""

import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx2
from pydantic import SecretStr, ValidationError

from app.config import REPO_ROOT, Settings, get_settings
from app.meetings.errors import FirefliesError
from app.meetings.service import ReferenceNotes
from quorum_contracts.meetings import (
    CommonTranscript,
    FirefliesMeeting,
    Participant,
    TranscriptSegment,
)

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60
MAX_RETRIES = 2
UNKNOWN_SPEAKER = "Unknown speaker"
UNTITLED = "Untitled meeting"
FAKE_MEETINGS_DIR = REPO_ROOT / "seed" / "meetings" / "fireflies"

LIST_QUERY = """
query RecentMeetings($limit: Int) {
  transcripts(limit: $limit) { id title date participants }
}
"""

TRANSCRIPT_QUERY = """
query Meeting($id: String!) {
  transcript(id: $id) {
    id title date participants
    meeting_attendees { displayName email }
    sentences { index speaker_name start_time end_time text }
    summary { overview action_items }
  }
}
"""


@dataclass(frozen=True)
class FirefliesTranscript:
    transcript: CommonTranscript
    notes: ReferenceNotes


class FirefliesClient:
    def __init__(
        self,
        api_url: str,
        api_key: SecretStr | None,
        *,
        transport: httpx2.BaseTransport | None = None,  # tests pass a MockTransport
        retry_wait_seconds: float = 1.0,
    ):
        self._api_url = api_url
        self._api_key = api_key
        self._transport = transport
        self._retry_wait_seconds = retry_wait_seconds

    def list_recent(self, limit: int) -> list[FirefliesMeeting]:
        data = self._query(LIST_QUERY, {"limit": limit})
        try:
            return [_to_listed(raw) for raw in data.get("transcripts") or []]
        except (KeyError, TypeError, ValueError, ValidationError):
            # `from None`: the error may quote Fireflies' answer (titles, emails).
            logger.warning("fireflies returned a meeting list Quorum can't read")
            raise FirefliesError("fireflies_error", retry=False) from None

    def get_transcript(self, fireflies_id: str) -> FirefliesTranscript:
        data = self._query(TRANSCRIPT_QUERY, {"id": fireflies_id})
        raw = data.get("transcript")
        if raw is None:
            raise FirefliesError("fireflies_not_found", retry=False)
        return to_common_transcript(raw)

    def _query(self, query: str, variables: dict) -> dict:
        if self._api_key is None:
            raise FirefliesError("fireflies_not_configured", retry=False)
        # The only place the key is unwrapped: it goes into the request header and nowhere else.
        headers = {"Authorization": f"Bearer {self._api_key.get_secret_value()}"}
        body = {"query": query, "variables": variables}
        with httpx2.Client(timeout=TIMEOUT_SECONDS, transport=self._transport) as client:
            for attempt in range(1, MAX_RETRIES + 2):
                response = self._send(client, headers, body, attempt)
                if response is not None:
                    return _read_data(response)
                if attempt <= MAX_RETRIES:
                    time.sleep(self._retry_wait_seconds * attempt)
        raise FirefliesError("fireflies_unavailable", retry=True)

    def _send(
        self, client: httpx2.Client, headers: dict, body: dict, attempt: int
    ) -> httpx2.Response | None:
        """The response, or None when the call failed in a way worth retrying."""
        try:
            response = client.post(self._api_url, json=body, headers=headers)
        except httpx2.TransportError as error:  # timeouts and connection failures
            logger.warning("fireflies call failed (attempt %d): %s", attempt, type(error).__name__)
            return None
        if response.status_code == 429 or response.status_code >= 500:
            logger.warning(
                "fireflies call failed (attempt %d): HTTP %d", attempt, response.status_code
            )
            return None
        return response


class FakeFirefliesClient:
    """Same functions as FirefliesClient, answered from saved synthetic meetings."""

    def __init__(self, meetings_dir: Path = FAKE_MEETINGS_DIR):
        self._meetings_dir = meetings_dir

    def list_recent(self, limit: int) -> list[FirefliesMeeting]:
        newest_first = sorted(self._all(), key=lambda raw: raw["date"], reverse=True)
        return [_to_listed(raw) for raw in newest_first[:limit]]

    def get_transcript(self, fireflies_id: str) -> FirefliesTranscript:
        for raw in self._all():
            if raw["id"] == fireflies_id:
                return to_common_transcript(raw)
        raise FirefliesError("fireflies_not_found", retry=False)

    def _all(self) -> list[dict]:
        return [json.loads(path.read_text()) for path in sorted(self._meetings_dir.glob("*.json"))]


def get_fireflies_client(settings: Settings | None = None) -> FirefliesClient | FakeFirefliesClient:
    settings = settings or get_settings()
    if settings.use_fakes:
        return FakeFirefliesClient()
    return FirefliesClient(settings.fireflies_api_url, settings.fireflies_api_key)


def to_common_transcript(raw: dict) -> FirefliesTranscript:
    """Fireflies' transcript format → the common transcript form, plus its reference notes."""
    try:
        segments = [_segment(s) for s in raw.get("sentences") or [] if _has_text(s)]
        if not segments:
            raise FirefliesError("fireflies_empty_transcript", retry=False)
        transcript = CommonTranscript(
            title=(raw.get("title") or "").strip() or UNTITLED,
            held_at=_from_epoch_ms(raw["date"]),
            participants=_participants(raw),
            segments=segments,
        )
    except (KeyError, TypeError, ValueError, ValidationError):
        # `from None`: a validation error quotes the input, which may be transcript text.
        raise FirefliesError("fireflies_bad_transcript", retry=False) from None
    return FirefliesTranscript(transcript=transcript, notes=_notes(raw))


def _read_data(response: httpx2.Response) -> dict:
    if response.status_code in (401, 403):
        logger.warning("fireflies refused the API key: HTTP %d", response.status_code)
        raise FirefliesError("fireflies_rejected_key", retry=False)
    if response.status_code >= 400:
        logger.warning("fireflies call failed: HTTP %d", response.status_code)
        raise FirefliesError("fireflies_error", retry=False)
    try:
        body = response.json()
    except ValueError:  # e.g. a maintenance page instead of JSON
        body = None
    if not isinstance(body, dict):
        logger.warning("fireflies answered with something other than a JSON object")
        raise FirefliesError("fireflies_error", retry=False)
    error_codes = {error.get("code") for error in body.get("errors") or []}
    if "object_not_found" in error_codes:
        raise FirefliesError("fireflies_not_found", retry=False)
    if error_codes:
        logger.warning("fireflies returned errors: %s", sorted(map(str, error_codes)))
        raise FirefliesError("fireflies_error", retry=False)
    return body.get("data") or {}


def _to_listed(raw: dict) -> FirefliesMeeting:
    return FirefliesMeeting(
        fireflies_id=raw["id"],
        title=(raw.get("title") or "").strip() or UNTITLED,
        held_at=_from_epoch_ms(raw["date"]),
        participants=raw.get("participants") or [],
    )


def _has_text(sentence: dict) -> bool:
    return bool((sentence.get("text") or "").strip())


def _segment(sentence: dict) -> TranscriptSegment:
    start_ms = round(float(sentence["start_time"]) * 1000)
    end_ms = max(start_ms, round(float(sentence["end_time"]) * 1000))
    return TranscriptSegment(
        speaker_label=(sentence.get("speaker_name") or "").strip() or UNKNOWN_SPEAKER,
        start_ms=start_ms,
        end_ms=end_ms,
        text=sentence["text"],
    )


def _participants(raw: dict) -> list[Participant]:
    """Attendees with their emails; without attendee data, the distinct speaker names."""
    participants = []
    for attendee in raw.get("meeting_attendees") or []:
        name = (attendee.get("displayName") or attendee.get("email") or "").strip()
        if name:
            participants.append(Participant(name=name, email=attendee.get("email")))
    if participants:
        return participants
    speakers = dict.fromkeys(s.get("speaker_name") for s in raw.get("sentences") or [])
    return [Participant(name=name) for name in speakers if name and name.strip()]


def _notes(raw: dict) -> ReferenceNotes:
    """Fireflies' own summary. It is reference only, so anything that isn't text is dropped
    rather than failing the import."""
    summary = raw.get("summary")
    if not isinstance(summary, dict):
        return ReferenceNotes(overview=None)
    overview = summary.get("overview")
    if not isinstance(overview, str):
        overview = ""
    items = summary.get("action_items") or []
    lines = items.splitlines() if isinstance(items, str) else items
    if not isinstance(lines, list):
        lines = []
    return ReferenceNotes(
        overview=overview.strip() or None,
        action_items=[line.strip() for line in lines if isinstance(line, str) and line.strip()],
    )


def _from_epoch_ms(value: float) -> datetime:
    return datetime.fromtimestamp(float(value) / 1000, UTC)
