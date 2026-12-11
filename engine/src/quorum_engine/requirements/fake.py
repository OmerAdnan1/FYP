"""Offline model response for the extraction prompt, using the synthetic document's words."""

import json
import re

from quorum_engine.requirements.consolidate import ConflictAnswer, PairAnswer
from quorum_engine.requirements.coverage import NetAnswer, NetItem
from quorum_engine.requirements.extract import Candidate, Candidates
from quorum_engine.requirements.split import SplitAnswer
from quorum_engine.requirements.triage import SectionLabel, Triage

_BOILERPLATE = re.compile(r"\b(cover|contents|copyright|disclaimer)\b", re.IGNORECASE)
_CONDITION = re.compile(r"\bIf [^,]+,")  # "If the supplier proposes on-premises hosting,"
# "… protect Beta's data and confirm that it holds …": two requirements in one sentence.
# A list item's "…; and" ending joins items, it does not hold a second requirement.
_SEVERAL = re.compile(r" and (?=confirm )|; (?!and\b|or\b)")


def fake_triage(prompt: str) -> Triage:
    """Cover, contents and legal-notice headings are sure boilerplate; the rest is kept."""
    records = json.loads(_data_block(prompt))
    return Triage(
        sections=[
            SectionLabel(
                section=record["section"],
                label="boilerplate" if _BOILERPLATE.search(record["heading"]) else "requirements",
                confident=True,
            )
            for record in records
        ]
    )


def _data_block(prompt: str) -> str:
    """The JSON line inside the random `<<RFP_…>>` tags."""
    lines = prompt.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("<<RFP_"))
    return lines[start + 1]


_NET_ACCEPTS = re.compile(r"\b(must|shall|should|may|will|expected to)\b", re.IGNORECASE)


def fake_net(prompt: str) -> NetAnswer:
    """Accepts every sentence with a modal verb or "expected to"; rejects the rest."""
    items = []
    for record in json.loads(_data_block(prompt)):
        modal = _NET_ACCEPTS.search(f"{record['lead_in']} {record['text']}")
        word = modal[1].lower() if modal else ""
        items.append(
            NetItem(
                id=record["id"],
                is_requirement=modal is not None,
                kind="content",
                priority={"must": "must", "shall": "must", "should": "should", "may": "may"}.get(
                    word
                ),
            )
        )
    return NetAnswer(items=items)


def fake_candidates(prompt: str) -> Candidates:
    _, records, _ = prompt.splitlines()
    items = []
    for record in json.loads(records)["blocks"]:
        text = record["text"]
        modal = re.search(r"\b(must|shall|should|may)\b", record["lead_in"] + " " + text, re.I)
        columns = {
            key.casefold(): value
            # A merged or short row can have fewer cells than columns.
            for key, value in zip(record["columns"] or [], record["cells"] or [], strict=False)
        }
        if columns.get("requirement") and columns.get("mandatory"):
            items.append(
                Candidate(
                    block=record["block"],
                    quote=columns["requirement"],
                    kind="content",
                    priority={"yes": "must", "desirable": "should"}.get(
                        columns["mandatory"].casefold()
                    ),
                )
            )
            continue
        if modal is None:
            continue
        priority = modal[1].lower()
        condition = _CONDITION.search(text)
        items.append(
            Candidate(
                block=record["block"],
                quote=text,
                kind="submission"
                if re.search(r"\b(proposals?|submit|submission)\b", text, re.I)
                else "content",
                priority="must" if priority == "shall" else priority,
                condition=condition[0] if condition else None,
                several_requirements=bool(_SEVERAL.search(text)),
            )
        )
    return Candidates(items=items)


def fake_conflicts(prompt: str) -> ConflictAnswer:
    """Two items cannot both hold when their numbers differ and one says "exactly"
    ("at least 5 engineers" vs "Exactly 3 engineers"); any other pair can."""
    data = json.loads(_data_block(prompt))
    texts = {item["id"]: item["text"] for item in data["requirements"]}
    return ConflictAnswer(
        pairs=[
            PairAnswer(a=a, b=b, can_both_hold=not _contradict(texts[a], texts[b]))
            for a, b in data["pairs"]
        ]
    )


def _contradict(first: str, second: str) -> bool:
    numbers_differ = set(re.findall(r"\d+", first)) != set(re.findall(r"\d+", second))
    exactly = re.search(r"\bexactly\b", first + " " + second, re.IGNORECASE)
    return numbers_differ and exactly is not None


def fake_split(prompt: str) -> SplitAnswer:
    """Cut before " and confirm " and after "; ", keeping every word of the sentence."""
    sentence = json.loads(_data_block(prompt))["sentence"]
    return SplitAnswer(parts=_SEVERAL.split(sentence))
