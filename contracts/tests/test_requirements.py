"""The requirement types M6 hands to the API, the web screen and M7 (M6 plan, "Contracts")."""

import pytest
from pydantic import ValidationError

from quorum_contracts.requirements import (
    Coverage,
    Requirement,
    RequirementSource,
    ResponseSection,
    ResponseStructure,
)

SOURCE = RequirementSource(
    page=4, clause="4.2(b)", location="p. 4", quote="The supplier shall staff a service desk."
)


def extracted(**changes: object) -> Requirement:
    values: dict[str, object] = {
        "id": "r-00000001",
        "clause": "4.2(b)",
        "text": "The supplier shall staff a service desk.",
        "kind": "content",
        "priority": "must",
        "group_id": "g-1",
        "origin": "extracted",
        "source": SOURCE,
        "created_by": None,
    }
    values.update(changes)
    return Requirement.model_validate(values)


def test_an_extracted_requirement_points_to_its_clause_and_quote() -> None:
    requirement = extracted()
    assert requirement.source is not None
    assert requirement.source.quote == "The supplier shall staff a service desk."
    assert (requirement.basis, requirement.prohibition, requirement.kept_as_is) == (
        "explicit",
        False,
        False,
    )


def test_an_extracted_requirement_without_a_source_is_rejected() -> None:
    with pytest.raises(ValidationError):
        extracted(source=None)


def test_a_requirement_a_person_added_has_no_source() -> None:
    added = extracted(origin="added", source=None, created_by="u-1", clause="Added 1")
    assert added.source is None
    with pytest.raises(ValidationError):
        extracted(origin="added", created_by="u-1")


def test_an_inferred_requirement_is_always_unclear() -> None:
    with pytest.raises(ValidationError):
        extracted(basis="inferred")
    inferred = extracted(basis="inferred", unclear="inferred from the quoted sentence")
    assert inferred.unclear


def test_a_split_part_names_the_requirement_it_came_from() -> None:
    with pytest.raises(ValidationError):
        extracted(origin="split", clause="4.2(b)-1")
    part = extracted(origin="split", clause="4.2(b)-1", split_from="r-00000001")
    assert part.split_from == "r-00000001"


def test_not_applicable_needs_a_reason() -> None:
    with pytest.raises(ValidationError):
        extracted(not_applicable="   ")
    assert extracted(not_applicable="No fax server").not_applicable == "No fax server"


def test_unknown_kind_or_priority_is_rejected() -> None:
    with pytest.raises(ValidationError):
        extracted(kind="commercial")
    with pytest.raises(ValidationError):
        extracted(priority="optional")


def test_a_docx_source_has_no_page() -> None:
    source = RequirementSource(
        page=None, clause="3", location="3 Scope > para 12", quote="Bidders must reply."
    )
    assert source.page is None and source.bbox is None


def test_coverage_is_complete_only_when_no_block_failed_or_was_unreadable() -> None:
    assert Coverage(processed=10, skipped_boilerplate=3).complete
    assert not Coverage(processed=10, failed=1).complete
    assert not Coverage(processed=10, unreadable=1).complete


def section(section_id: str, order: int, parent_id: str | None = None) -> ResponseSection:
    return ResponseSection(
        id=section_id,
        order=order,
        parent_id=parent_id,
        title=f"Section {section_id}",
        kind="section",
        basis="explicit",
        origin="extracted",
    )


def test_a_response_section_must_have_its_parent_in_the_structure() -> None:
    ResponseStructure(sections=[section("a", 1), section("b", 2, parent_id="a")], rules=[])
    with pytest.raises(ValidationError):
        ResponseStructure(sections=[section("b", 1, parent_id="missing")], rules=[])


def test_response_section_ids_are_unique() -> None:
    with pytest.raises(ValidationError):
        ResponseStructure(sections=[section("a", 1), section("a", 2)], rules=[])
