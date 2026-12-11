"""Validate a proposed quote against its cited source block."""

import re

from quorum_contracts.requirements import Requirement, RequirementSource
from quorum_engine.requirements.document import Block, location
from quorum_engine.requirements.extract import Candidate
from quorum_engine.requirements.quotes import find_supported_span

# The RFP's own words decide too, so a prohibition is kept even when the model missed it.
_NEGATED_MODAL = re.compile(r"\b(must|shall|may|will)\s+not\b", re.IGNORECASE)
_MODAL = re.compile(r"\b(must|shall|should|may)\b", re.IGNORECASE)
_STRONG = {"must", "shall"}  # these mean priority "must"; should and may are weaker


def verify(candidate: Candidate, block: Block, ident: str) -> Requirement | None:
    match = find_supported_span(candidate.quote, block.text)
    if match is None:
        return None
    condition = _verified_condition(candidate.condition, block.text)
    lost = candidate.condition is not None and condition is None
    text = f"{block.lead_in} {match.span}" if block.lead_in else match.span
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
        text=text,
        kind=candidate.kind,
        priority=None if candidate.kind == "evaluation" else candidate.priority,
        group_id=None,
        origin="extracted",
        unclear=_unclear(candidate, text, exact=match.exact, condition_lost=lost),
        basis=candidate.basis,
        condition=condition,
        prohibition=candidate.prohibition or bool(_NEGATED_MODAL.search(match.span)),
        source=source,
        created_by=None,
    )


def _unclear(candidate: Candidate, text: str, *, exact: bool, condition_lost: bool) -> str | None:
    """Every reason a person should look at the item, or None when there is none."""
    reasons = []
    if not exact:
        reasons.append("Check the near-match quote.")
    if candidate.basis == "inferred":
        reasons.append("Inferred from the quoted sentence.")
    if candidate.kind == "content" and candidate.priority is None:
        reasons.append("No priority stated.")  # unknown strength is never "optional" (D11)
    if condition_lost:
        reasons.append("The condition was not found in the RFP.")
    clash = _priority_clash(text, candidate.priority) if candidate.kind != "evaluation" else None
    if clash:
        reasons.append(clash)
    return " ".join(reasons) or None


def _priority_clash(text: str, priority: str | None) -> str | None:
    """The RFP's first modal verb against the model's priority. A clash is only reported,
    never corrected: the person decides which one is right."""
    modal = _MODAL.search(text)
    if modal is None or priority is None:
        return None
    word = modal[1].lower()
    if (word in _STRONG) == (priority == "must"):
        return None
    return f'The RFP says "{word}" but the priority is "{priority}".'


def _verified_condition(condition: str | None, source: str) -> str | None:
    """The RFP's own words for the model's condition, or None when it is not in the block."""
    if condition is None:
        return None
    match = find_supported_span(condition, source)
    return match.span if match else None
