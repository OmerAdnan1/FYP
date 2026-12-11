"""Skipped sections, the coverage ledger and forcing a section in (M6 ticket #36)."""

from collections.abc import Iterator

import pymupdf
import pytest

from app.jobs.service import run_one
from app.jobs.worker import HANDLERS


def rfp_with_a_copyright_page() -> bytes:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for y, text, size in [
            (60, "Copyright", 16),
            (85, "This document must not be copied.", 10),
            (120, "1 Support", 16),
            (145, "1.1 The supplier must staff a help desk.", 10),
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


def upload(client, login, author) -> str:
    login(author)
    doc = client.post(
        "/documents", json={"title": "Synthetic tender", "document_type": "tender_response"}
    ).json()["document_id"]
    files = {"file": ("rfp.pdf", rfp_with_a_copyright_page(), "application/pdf")}
    assert client.post(f"/documents/{doc}/rfp", files=files).status_code == 202
    return doc


def test_a_skipped_section_is_listed_and_the_ledger_counts_it(
    client, db, login, alpha_author, fake_settings
) -> None:
    doc = upload(client, login, alpha_author)
    assert run_one(db, HANDLERS).state == "succeeded"

    body = client.get(f"/documents/{doc}/requirements").json()
    [skipped] = body["notes"]["skipped_sections"]
    assert (skipped["section_id"], skipped["heading"]) == ("S1", "Copyright")
    assert body["notes"]["coverage"]["skipped_boilerplate"] == 2
    assert [r["clause"] for r in body["requirements"]] == ["1.1"]


def test_forcing_a_skipped_section_in_extracts_it_and_clears_the_notice(
    client, db, login, alpha_author, fake_settings
) -> None:
    doc = upload(client, login, alpha_author)
    run_one(db, HANDLERS)

    forced = client.post(f"/documents/{doc}/rfp/sections/S1/include")
    assert forced.status_code == 202
    assert run_one(db, HANDLERS).state == "succeeded"

    body = client.get(f"/documents/{doc}/requirements").json()
    texts = [r["text"] for r in body["requirements"]]
    assert all(
        r["group_id"] in {g["id"] for g in body["groups"]}
        for r in body["requirements"]
        if r["kind"] == "content"
    )
    assert "This document must not be copied." in texts
    assert body["notes"]["skipped_sections"] == []
    assert body["notes"]["coverage"]["skipped_boilerplate"] == 0


def test_only_an_author_can_force_a_section_in(
    client, db, login, alpha_author, alpha_reviewer, fake_settings
) -> None:
    doc = upload(client, login, alpha_author)
    run_one(db, HANDLERS)
    login(alpha_reviewer)
    assert client.post(f"/documents/{doc}/rfp/sections/S1/include").status_code == 403


def test_another_organization_cannot_force_a_section_in(
    client, db, login, alpha_author, beta_author, fake_settings
) -> None:
    doc = upload(client, login, alpha_author)
    run_one(db, HANDLERS)
    login(beta_author)
    assert client.post(f"/documents/{doc}/rfp/sections/S1/include").status_code == 404


def test_forcing_a_section_that_was_not_skipped_is_refused(
    client, db, login, alpha_author, fake_settings
) -> None:
    doc = upload(client, login, alpha_author)
    run_one(db, HANDLERS)
    assert client.post(f"/documents/{doc}/rfp/sections/S2/include").status_code == 409
