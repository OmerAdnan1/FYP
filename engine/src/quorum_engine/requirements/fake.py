"""Offline model response for the extraction prompt, using the synthetic document's words."""

import json
import re

from quorum_engine.requirements.extract import Candidate, Candidates


def fake_candidates(prompt: str) -> Candidates:
    _, records, _ = prompt.splitlines()
    items = []
    for record in json.loads(records):
        text = record["text"]
        modal = re.search(r"\b(must|shall|should|may)\b", text, re.I)
        if modal is None:
            continue
        priority = modal[1].lower()
        items.append(
            Candidate(
                block=record["block"],
                quote=text,
                kind="submission"
                if re.search(r"\b(proposals?|submit|submission)\b", text, re.I)
                else "content",
                priority="must" if priority == "shall" else priority,
            )
        )
    return Candidates(items=items)
