"""Author corrections to the extracted requirements, saved by the API (M6 ticket #41)."""

from collections.abc import Iterator

import pymupdf
import pytest
from sqlalchemy import select

from app.jobs.service import run_one
from app.jobs.worker import HANDLERS
from app.requirements.models import RequirementGroup, RequirementRow, RequirementSet


def two_clause_rfp() -> bytes:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for y, text, size in [
            (60, "1 Support", 16),
            (85, "1.1 The supplier must staff a help desk.", 10),
            (105, "1.2 The supplier shall report every month.", 10),
        ]:
            page.insert_text((50, y), text, fontsize=size)
        return pdf.tobytes()


@pytest.fixture
def fake_settings(tmp_path, monkeypatch) -> Iterator[None]:
    from app.config import get_settings

    monkeypatch.setenv("USE_FAKES", "true")
    monkeypatch.setenv("USE_REAL_MODEL", "false")
    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def extracted(client, db, login, alpha_author, fake_settings) -> str:
    """A document whose synthetic RFP has been extracted; returns its id."""
    login(alpha_author)
    doc = client.post(
        "/documents", json={"title": "Synthetic tender", "document_type": "tender_response"}
    ).json()["document_id"]
    files = {"file": ("rfp.pdf", two_clause_rfp(), "application/pdf")}
    client.post(f"/documents/{doc}/rfp", files=files)
    assert run_one(db, HANDLERS).state == "succeeded"
    return doc


def current(client, doc: str) -> dict:
    return client.get(f"/documents/{doc}/requirements").json()


def by_clause(body: dict) -> dict[str, dict]:
    return {r["clause"]: r for r in body["requirements"]}


def correct(client, doc: str, change: dict, revision: int | None = None):
    if revision is None:
        revision = current(client, doc)["set"]["revision"]
    return client.post(
        f"/documents/{doc}/requirements/corrections",
        json={"expected_revision": revision, **change},
    )


def test_a_split_and_a_not_applicable_persist_and_the_original_is_kept(
    client, extracted, alpha_author
) -> None:
    first = by_clause(current(client, extracted))
    help_desk, report = first["1.1"]["id"], first["1.2"]["id"]

    split = correct(
        client,
        extracted,
        {"action": "split", "id": help_desk, "parts": ["Staff a help desk.", "Answer calls."]},
    )
    assert split.status_code == 200
    reason = {"action": "not_applicable", "id": report, "reason": "Covered by the SLA annex"}
    assert correct(client, extracted, reason).status_code == 200

    body = current(client, extracted)
    rows = by_clause(body)
    assert [rows["1.1-1"]["text"], rows["1.1-2"]["text"]] == ["Staff a help desk.", "Answer calls."]
    assert rows["1.1-1"]["origin"] == "split" and rows["1.1-1"]["split_from"] == help_desk
    assert rows["1.1-1"]["created_by"] == str(alpha_author.id)
    assert rows["1.2"]["not_applicable"] == "Covered by the SLA annex"
    assert "1.1" not in rows
    assert body["set"]["revision"] == 2
    # "Show original": the first extraction, untouched.
    assert [(r["clause"], r["text"]) for r in body["original"]] == [
        ("1.1", "1.1 The supplier must staff a help desk."),
        ("1.2", "1.2 The supplier shall report every month."),
    ]


def test_not_applicable_needs_a_reason(client, extracted) -> None:
    rid = by_clause(current(client, extracted))["1.2"]["id"]
    blank = correct(client, extracted, {"action": "not_applicable", "id": rid, "reason": "  "})
    assert blank.status_code == 422


def test_a_write_naming_an_older_revision_is_refused(client, extracted) -> None:
    rid = by_clause(current(client, extracted))["1.2"]["id"]
    edit = {"action": "edit", "id": rid, "text": "Report monthly."}
    assert correct(client, extracted, edit, revision=0).status_code == 200
    stale = correct(client, extracted, {**edit, "text": "Report weekly."}, revision=0)
    assert stale.status_code == 409


def test_rows_are_only_ever_superseded_never_changed(client, db, extracted) -> None:
    before = {
        row.id: (row.data, row.position, row.created_by, row.status)
        for row in db.scalars(select(RequirementRow)).all()
    }
    rid = by_clause(current(client, extracted))["1.1"]["id"]
    correct(client, extracted, {"action": "edit", "id": rid, "text": "Staff a help desk."})
    db.expire_all()
    for row in db.scalars(select(RequirementRow).where(RequirementRow.id.in_(before))).all():
        data, position, created_by, status = before[row.id]
        assert (row.data, row.position, row.created_by) == (data, position, created_by)
        assert row.status == status or (status, row.status) == ("active", "superseded")


def test_edit_merge_keep_restore_add_and_move(client, db, extracted, alpha_author) -> None:
    rows = by_clause(current(client, extracted))
    one, two = rows["1.1"]["id"], rows["1.2"]["id"]
    item = db.scalars(select(RequirementSet)).first()
    group = RequirementGroup(org_id=item.org_id, set_id=item.id, name="Support", order=0)
    db.add(group)
    db.flush()

    assert correct(client, extracted, {"action": "keep", "id": one}).status_code == 200
    assert correct(client, extracted, {"action": "move", "id": one, "group_id": str(group.id)})
    merged = correct(client, extracted, {"action": "merge", "id": one, "other_id": two})
    assert merged.status_code == 200
    [only] = current(client, extracted)["requirements"]
    assert only["clause"] == "1.1 + 1.2"
    assert only["origin"] == "edited" and only["kept_as_is"] and only["group_id"] == str(group.id)

    added = {
        "action": "add",
        "text": "Name a service manager.",
        "group_id": str(group.id),
        "priority": "must",
    }
    assert correct(client, extracted, added).status_code == 200
    new = by_clause(current(client, extracted))["Added 1"]
    assert new["origin"] == "added" and new["source"] is None
    assert new["created_by"] == str(alpha_author.id)

    missing = correct(client, extracted, {"action": "move", "id": one, "group_id": "nope"})
    assert missing.status_code == 404  # `one` was merged away


def test_only_the_author_can_correct(client, extracted, login, alpha_reviewer) -> None:
    rid = by_clause(current(client, extracted))["1.1"]["id"]
    login(alpha_reviewer)
    assert correct(client, extracted, {"action": "keep", "id": rid}, revision=0).status_code == 403


def test_another_organization_cannot_correct(client, extracted, login, beta_author) -> None:
    rid = by_clause(current(client, extracted))["1.1"]["id"]
    login(beta_author)
    assert correct(client, extracted, {"action": "keep", "id": rid}, revision=0).status_code == 404
