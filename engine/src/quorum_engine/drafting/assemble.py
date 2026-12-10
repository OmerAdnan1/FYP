"""Turn drafted sections into what is committed and reported: claims files (contract 4.5)
and coverage per requirement (plan D12).

Coverage is judged per section: claims are not linked to single requirements, so every
requirement answered by a section gets that section's worst state.
"""

import json
import secrets
from datetime import datetime
from typing import get_args

from quorum_engine.drafting.loop import SectionResult
from quorum_engine.drafting.types import CoverageState, Evidence, OutlineSection, Requirement

# Worst first: a section is as good as its weakest part.
_WORST_FIRST: list[CoverageState] = ["conflict", "gap", "missing_input", "partial", "supported"]


def claims_file(
    result: SectionResult, evidence: list[Evidence], checked_at: datetime
) -> bytes | None:
    """`claims/<key>.json` for one section, or None when it has no claims. Each claim keeps
    a snapshot of its evidence, so the export never needs Memory."""
    if not result.claims:
        return None
    by_id = {item.evidence_id: item for item in evidence}
    claims = [
        {
            "id": f"c-{secrets.token_hex(4)}",
            "sentence": claim.sentence,
            "state": claim.state,
            "evidence": [
                by_id[evidence_id].model_dump()
                for evidence_id in claim.evidence_ids
                if evidence_id in by_id
            ],
            "regenerations": result.regenerations,
            "checked_at": checked_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        for claim in result.claims
    ]
    return (json.dumps({"claims": claims}, indent=2, ensure_ascii=False) + "\n").encode()


def section_state(result: SectionResult) -> CoverageState:
    states = {claim.state for claim in result.claims}
    if result.gaps or not result.claims:
        states.add("gap")
    if "{{< input" in result.markdown:
        states.add("missing_input")
    return next(state for state in _WORST_FIRST if state in states)


def coverage(
    sections: list[OutlineSection],
    results: dict[str, SectionResult],
    requirements: list[Requirement],
) -> list[dict]:
    """One row per requirement, in RFP order: ids and states only."""
    section_of = {rid: section.key for section in sections for rid in section.requirement_ids}
    rows = []
    for requirement in requirements:
        key = section_of.get(requirement.id)
        if requirement.not_applicable or key is None:
            state: CoverageState = "not_applicable" if requirement.not_applicable else "gap"
        else:
            state = section_state(results[key])
        rows.append({"requirement_id": requirement.id, "state": state, "section_key": key})
    return rows


def count_states(rows: list[dict]) -> dict[str, int]:
    counts = dict.fromkeys(get_args(CoverageState), 0)
    for row in rows:
        counts[row["state"]] += 1
    return counts
