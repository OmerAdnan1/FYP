"""Triage and the coverage ledger (M6 plan step 4, D10, D14; ticket #36)."""

import pymupdf

from quorum_engine.llm import ModelRefused
from quorum_engine.requirements.extract import Candidates
from quorum_engine.requirements.grouping import GroupAnswer
from quorum_engine.requirements.pipeline import extract_requirements
from quorum_engine.requirements.structure import DetailsAnswer, OutlineAnswer
from quorum_engine.requirements.triage import SectionLabel, Triage


def three_section_pdf() -> bytes:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for y, text, size in [
            (60, "Legal notice", 16),
            (85, "This document is the property of Beta Ltd.", 10),
            (120, "1 Support", 16),
            (145, "1.1 The supplier must staff a help desk.", 10),
            (180, "2 Delivery", 16),
            (205, "2.1 Bidders shall send a PDF.", 10),
        ]:
            page.insert_text((50, y), text, fontsize=size)
        return pdf.tobytes()


class Model:
    """Labels sections as told, refuses the sections in `refuse`, quotes every block."""

    def __init__(self, labels: dict[str, tuple[str, bool]], refuse: set[str] = frozenset()):
        self.labels = labels
        self.refuse = refuse
        self.calls: list[str] = []

    def complete_json(self, system, user, schema):
        if schema is GroupAnswer:
            return GroupAnswer(groups=[])
        if schema in (DetailsAnswer, OutlineAnswer):
            return schema()
        self.calls.append(schema.__name__)
        if schema is Triage:
            return Triage(
                sections=[
                    SectionLabel(section=section, label=label, confident=sure)
                    for section, (label, sure) in self.labels.items()
                ]
            )
        assert schema is Candidates
        if any(f'"{text}' in user for text in self.refuse):
            raise ModelRefused("refused")
        import json

        blocks = json.loads(user.splitlines()[1])["blocks"]
        items = [
            {"block": b["block"], "quote": b["text"].split(" ", 1)[1], "kind": "content",
             "priority": "must"}
            for b in blocks
            if " must " in b["text"] or " shall " in b["text"]
        ]  # fmt: skip
        return Candidates.model_validate({"items": items})


def test_sure_boilerplate_is_skipped_listed_and_counted() -> None:
    model = Model({"S1": ("boilerplate", True), "S2": ("requirements", True)})
    result = extract_requirements(three_section_pdf(), model, model="test")

    [skipped] = result.notes.skipped_sections
    assert (skipped.section_id, skipped.heading) == ("S1", "Legal notice")
    assert result.notes.coverage.skipped_boilerplate == 2  # its heading and paragraph
    assert [r.clause for r in result.requirements] == ["1.1", "2.1"]
    assert result.notes.coverage.complete


def test_unsure_boilerplate_is_kept() -> None:
    model = Model({"S1": ("boilerplate", False)})
    result = extract_requirements(three_section_pdf(), model, model="test")
    assert result.notes.skipped_sections == []
    assert result.notes.coverage.skipped_boilerplate == 0


def test_a_refused_section_is_failed_not_empty_and_the_rest_still_runs() -> None:
    model = Model({}, refuse={"1.1 The supplier"})
    result = extract_requirements(three_section_pdf(), model, model="test")

    assert [r.clause for r in result.requirements] == ["2.1"]
    failed = [entry for entry in result.ledger if entry.disposition == "failed"]
    assert {entry.section for entry in failed} == {"S2"}
    assert not result.notes.coverage.complete


def test_forcing_a_section_in_extracts_only_it_without_triage() -> None:
    model = Model({"S1": ("boilerplate", True)})
    result = extract_requirements(three_section_pdf(), model, model="test", only={"S3"})

    assert "Triage" not in model.calls
    assert [r.clause for r in result.requirements] == ["2.1"]
    assert {entry.section for entry in result.ledger} == {"S3"}


def test_every_requirement_gets_its_own_random_id() -> None:
    result = extract_requirements(three_section_pdf(), Model({}), model="test")
    ids = [r.id for r in result.requirements]
    assert len(set(ids)) == len(ids)
    assert all(i.startswith("r-") and len(i) == 10 for i in ids)
