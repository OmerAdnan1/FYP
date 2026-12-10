"""What a Generate run reads from other modules: requirements (M6), company evidence (M4)
and the claim checker (M5). None is on `dev` yet, so:

- `USE_FAKES=true`: the fakes below, built from synthetic seed data (plan section 6).
- otherwise: each source fails with its own Job error code until its module is merged.
  The run must never mark a claim Supported without a real check (rule 3).

When a module lands, replace its `Unavailable…` with a thin adapter here; nothing else in
generation changes.
"""

import json
import uuid
from dataclasses import dataclass
from typing import Protocol

from app.auth.session import SessionUser
from app.config import REPO_ROOT, Settings
from quorum_engine.drafting.loop import ClaimChecker, ClaimVerdict
from quorum_engine.drafting.types import DraftClaim, Evidence, Requirement

FAKE_REQUIREMENTS_FILE = REPO_ROOT / "seed" / "requirements" / "beta-rfp-2026-21.json"


class SourceUnavailable(Exception):
    """A module this run needs isn't built yet. `code` becomes the Job's error code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class RequirementSource(Protocol):
    def requirements(self, user: SessionUser, document_id: uuid.UUID) -> list[Requirement]: ...


class EvidenceSource(Protocol):
    def search(self, user: SessionUser, query: str, *, top_k: int) -> list[Evidence]:
        """Approved company evidence of the user's organization only (rules 1 and 5)."""
        ...


@dataclass(frozen=True)
class Sources:
    requirements: RequirementSource
    evidence: EvidenceSource
    checker: ClaimChecker


def get_sources(settings: Settings) -> Sources:
    if settings.use_fakes:
        return Sources(FakeRequirements(), FakeEvidence(), FakeChecker())
    return Sources(UnavailableRequirements(), UnavailableEvidence(), UnavailableChecker())


# --- fakes -------------------------------------------------------------------------------


class FakeRequirements:
    """The synthetic Beta RFP for every tender (M6 phase 0 fixture, provisional)."""

    def requirements(self, user: SessionUser, document_id: uuid.UUID) -> list[Requirement]:
        data = json.loads(FAKE_REQUIREMENTS_FILE.read_text(encoding="utf-8"))
        return [Requirement.model_validate(item) for item in data["requirements"]]


# Synthetic Alpha passages. A query gets the passages whose keywords it mentions, so some
# sections find evidence and others (commercials, legacy) get gaps, as in the demo.
_FAKE_PASSAGES = [
    (
        {"service desk", "ticket", "contact", "phone", "priority"},
        Evidence(
            evidence_id="fake-support-sla#p1",
            source_title="Alpha support SLA (synthetic)",
            location="p. 1",
            quote="The desk answers phone, email and chat; every contact becomes a ticket.",
        ),
    ),
    (
        {"office", "on-site", "laptop", "spare", "field"},
        Evidence(
            evidence_id="fake-delivery-policy-v4#p2",
            source_title="Alpha delivery policy v4 (synthetic)",
            location="p. 2",
            quote="Engineers visit client offices on a fixed weekly day, with spares on site.",
        ),
    ),
    (
        {"monitor", "security", "data", "network"},
        Evidence(
            evidence_id="fake-security-policy#p3",
            source_title="Alpha security policy (synthetic)",
            location="p. 3",
            quote="Client systems are monitored around the clock; data is encrypted.",
        ),
    ),
    (
        {"onboard", "new staff", "accounts", "company", "alpha", "team"},
        Evidence(
            evidence_id="fake-company-profile#p1",
            source_title="Alpha company profile (synthetic)",
            location="p. 1",
            quote="Alpha prepares laptops and accounts before a new starter's first day.",
        ),
    ),
]


class FakeEvidence:
    def search(self, user: SessionUser, query: str, *, top_k: int) -> list[Evidence]:
        text = query.lower()
        hits = [item for keywords, item in _FAKE_PASSAGES if any(k in text for k in keywords)]
        return hits[:top_k]


class FakeChecker:
    """Deterministic, keyed by sentence text (contract §8 M5 fake mode): a claim is
    supported when it cites evidence, otherwise it is a gap."""

    def check(self, claims: list[DraftClaim], evidence: list[Evidence]) -> list[ClaimVerdict]:
        known = {item.evidence_id for item in evidence}
        return [
            ClaimVerdict(state="supported", reason="fake checker")
            if set(claim.evidence_ids) & known
            else ClaimVerdict(state="gap", reason="fake checker: no evidence cited")
            for claim in claims
        ]


# --- not built yet -------------------------------------------------------------------------


class UnavailableRequirements:
    def requirements(self, user: SessionUser, document_id: uuid.UUID) -> list[Requirement]:
        raise SourceUnavailable("requirements_unavailable")  # M6


class UnavailableEvidence:
    def search(self, user: SessionUser, query: str, *, top_k: int) -> list[Evidence]:
        raise SourceUnavailable("memory_unavailable")  # M4


class UnavailableChecker:
    def check(self, claims: list[DraftClaim], evidence: list[Evidence]) -> list[ClaimVerdict]:
        raise SourceUnavailable("checker_unavailable")  # M5
