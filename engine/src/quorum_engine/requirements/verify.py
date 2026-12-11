"""Validate a proposed quote against its cited source block."""

from quorum_contracts.requirements import Requirement, RequirementSource
from quorum_engine.requirements.document import Block, location
from quorum_engine.requirements.extract import Candidate
from quorum_engine.requirements.quotes import find_supported_span


def verify(candidate: Candidate, block: Block, ident: str) -> Requirement | None:
    match = find_supported_span(candidate.quote, block.text)
    if match is None:
        return None
    unclear = None if match.exact else "Check the near-match quote."
    if candidate.kind == "content" and candidate.priority is None:
        unclear = "No priority stated."
    source = RequirementSource(
        page=block.page,
        clause=block.clause,
        location=location(block.page, block.heading_path, block.index),
        quote=match.span,
        exact=match.exact,
        bbox=list(block.bbox) if block.bbox else None,
    )
    return Requirement(
        id=ident,
        clause=block.clause,
        text=f"{block.lead_in} {match.span}" if block.lead_in else match.span,
        kind=candidate.kind,
        priority=None if candidate.kind == "evaluation" else candidate.priority,
        group_id=None,
        origin="extracted",
        unclear=unclear,
        source=source,
        created_by=None,
    )
