"""Domain errors raised by services, and the one place that maps them to HTTP status codes."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.documents import git_store
from app.documents.images import BadImage
from app.meetings.checks import TranscriptRefused
from app.meetings.errors import FirefliesError
from app.versions.workflow import NotAllowed
from quorum_engine.format_check import PandocUnavailable, Problem

logger = logging.getLogger(__name__)


class NotFound(Exception):
    """Missing, or belongs to another organization (never say which)."""


class Forbidden(Exception):
    """Logged in, but this user may not do this."""


class Conflict(Exception):
    """The request clashes with the current state (stale head, wrong state, one draft only)."""


class InvalidInput(Exception):
    """Well-formed JSON that still makes no sense, e.g. an unknown section key in an order."""


class FormatProblems(Exception):
    """The content is outside the allowed Markdown profile. Nothing was saved."""

    def __init__(self, problems: list[Problem]):
        super().__init__(f"{len(problems)} format problem(s)")
        self.problems = problems


class IntegrityFailure(Exception):
    """Git and PostgreSQL disagree about a submitted version. Never serve it."""


_STATUS = [
    (NotFound, status.HTTP_404_NOT_FOUND),
    (git_store.NotFound, status.HTTP_404_NOT_FOUND),
    (Forbidden, status.HTTP_403_FORBIDDEN),
    (Conflict, status.HTTP_409_CONFLICT),
    (NotAllowed, status.HTTP_409_CONFLICT),
    (git_store.StaleHead, status.HTTP_409_CONFLICT),
    (git_store.NoDraft, status.HTTP_409_CONFLICT),
    (git_store.DraftExists, status.HTTP_409_CONFLICT),
    (git_store.TagExists, status.HTTP_409_CONFLICT),
    (InvalidInput, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (BadImage, status.HTTP_422_UNPROCESSABLE_CONTENT),
]

_MESSAGES = {
    git_store.StaleHead: "The draft changed since you loaded it. Reload and try again.",
    git_store.NoDraft: "This version is not an editable draft.",
    git_store.DraftExists: "This document already has a draft.",
    git_store.TagExists: "This version number is already submitted.",
    git_store.NotFound: "Not found.",
}


def register_error_handlers(app: FastAPI) -> None:
    # Imported here: app.memory_adapter imports this module, so a top-level import is circular.
    from app.memory_adapter.errors import MemoryUnavailable, Unsupported

    app.add_exception_handler(MemoryUnavailable, _handler(status.HTTP_503_SERVICE_UNAVAILABLE))
    app.add_exception_handler(Unsupported, _handler(status.HTTP_501_NOT_IMPLEMENTED))
    for error_type, status_code in _STATUS:
        app.add_exception_handler(error_type, _handler(status_code))
    app.add_exception_handler(IntegrityFailure, _integrity_handler)
    app.add_exception_handler(FormatProblems, _format_handler)
    app.add_exception_handler(PandocUnavailable, _pandoc_handler)
    app.add_exception_handler(FirefliesError, _fireflies_handler)
    app.add_exception_handler(TranscriptRefused, _transcript_refused_handler)


def _handler(status_code: int):
    async def handle(request: Request, error: Exception) -> JSONResponse:
        detail = _MESSAGES.get(type(error)) or str(error) or "Request failed."
        return JSONResponse({"detail": detail}, status_code=status_code)

    return handle


async def _integrity_handler(request: Request, error: Exception) -> JSONResponse:
    # The message holds ids only (rule 8).
    logger.error("version integrity check failed: %s", error)
    return JSONResponse(
        {"detail": "This version failed its integrity check. An administrator must look at it."},
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


async def _format_handler(request: Request, error: FormatProblems) -> JSONResponse:
    return JSONResponse(
        {
            "detail": "This content isn't in the allowed format. Nothing was saved.",
            "problems": [
                {"section": problem.section, "message": problem.message}
                for problem in error.problems
            ],
        },
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


async def _pandoc_handler(request: Request, error: Exception) -> JSONResponse:
    logger.error("format check unavailable: %s", error)
    return JSONResponse(
        {"detail": "The format check isn't available (Pandoc not found). Nothing was saved."},
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


# What the user is told for each Fireflies failure. The code is returned too, for the screen.
_FIREFLIES_MESSAGES = {
    "fireflies_not_configured": "Fireflies isn't set up yet: the API key is missing.",
    "fireflies_rejected_key": "Fireflies refused the API key. Check FIREFLIES_API_KEY.",
    "fireflies_unavailable": "Fireflies isn't responding right now. Try Sync now again shortly.",
    "fireflies_not_found": "Fireflies has no meeting with this id.",
}


async def _fireflies_handler(request: Request, error: FirefliesError) -> JSONResponse:
    # No key at all is our setup problem (503); anything else came from Fireflies (502).
    status_code = (
        status.HTTP_503_SERVICE_UNAVAILABLE
        if error.code == "fireflies_not_configured"
        else status.HTTP_502_BAD_GATEWAY
    )
    detail = _FIREFLIES_MESSAGES.get(error.code, "Fireflies returned an error. Try again.")
    return JSONResponse({"detail": detail, "code": error.code}, status_code=status_code)


async def _transcript_refused_handler(request: Request, error: TranscriptRefused) -> JSONResponse:
    # The message never quotes the transcript (rule 8); the code is for the screen.
    return JSONResponse(
        {"detail": str(error), "code": error.code},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )
