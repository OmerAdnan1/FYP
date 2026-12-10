"""The evidence types Memory hands to Documentation (M4 plan, section 3)."""

from datetime import date

import pytest
from pydantic import ValidationError

from quorum_contracts.evidence import Evidence, EvidenceQuery, NewFact


def test_a_long_query_is_cut_to_500_characters_not_rejected() -> None:
    query = EvidenceQuery(text="onboarding " * 100)
    assert len(query.text) == 500


def test_an_empty_query_is_rejected() -> None:
    with pytest.raises(ValidationError):
        EvidenceQuery(text="")


@pytest.mark.parametrize("top_k", [0, 21])
def test_top_k_stays_between_1_and_20(top_k: int) -> None:
    with pytest.raises(ValidationError):
        EvidenceQuery(text="onboarding", top_k=top_k)


def test_a_query_searches_current_documents_and_facts_by_default() -> None:
    query = EvidenceQuery(text="onboarding")
    assert (query.top_k, query.include_superseded) == (8, False)
    assert query.kinds == ["document", "fact"]


def test_a_fact_needs_a_validity_start_and_a_short_statement() -> None:
    with pytest.raises(ValidationError):
        NewFact(statement="Onboarding takes six weeks", origin="manual", origin_id=None)
    with pytest.raises(ValidationError):
        NewFact(statement="x" * 1001, origin="manual", origin_id=None, valid_from=date.today())


def test_a_document_passage_without_page_has_no_bbox_or_dates() -> None:
    evidence = Evidence(
        evidence_id="e1",
        kind="document",
        source_id="delivery-policy",
        source_title="Delivery Policy",
        version_number=4,
        state="current",
        location="Delivery Policy > 3.2 Onboarding time",
        quote="Standard onboarding of a new client takes six weeks.",
        temporal="historical",
    )
    assert (evidence.page, evidence.bbox, evidence.valid_from, evidence.score) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.parametrize("source_ids", [["x"] * 101, [""], ["x" * 257]])
def test_source_filters_are_bounded(source_ids: list[str]) -> None:
    with pytest.raises(ValidationError):
        EvidenceQuery(text="onboarding", source_ids=source_ids)
