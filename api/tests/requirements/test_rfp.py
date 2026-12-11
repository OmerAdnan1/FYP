from pathlib import Path

from app.jobs.service import run_one
from app.jobs.worker import HANDLERS


def test_upload_job_read_cache_and_org_boundary(
    client, db, login, alpha_author, beta_author, tmp_path, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setenv("USE_REAL_MODEL", "false")
    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        login(alpha_author)
        doc = client.post(
            "/documents", json={"title": "Synthetic proposal", "document_type": "tender_response"}
        ).json()["document_id"]
        base = f"/documents/{doc}"
        pdf = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.pdf").read_bytes()
        files = {"file": ("demo.pdf", pdf, "application/pdf")}
        upload = client.post(base + "/rfp", files=files)
        assert upload.status_code == 202
        job = run_one(db, HANDLERS)
        assert job.state == "succeeded"
        current = client.get(base + "/requirements").json()
        assert current["set"]["status"] == "ready"
        assert current["requirements"] and current["notes"]["ignored_instruction_lines"] == 1
        outline = client.get(base + "/response-structure").json()
        assert outline["sections"][0]["page_limit"] == 30
        assert outline["metadata"]["reference"] == "RFP 2026-21"
        from uuid import UUID

        from app.auth.session import load_session_user
        from app.generation.m6 import tender_inputs
        from quorum_engine.drafting.outline import pick_outline

        user = load_session_user(db, alpha_author.id)
        template = pick_outline(Path("templates/_outlines"), user.org_id, "tender_response")
        reqs, sections = tender_inputs(db, user, UUID(doc), template, None)
        assert [s.title for s in sections] == [s["title"] for s in outline["sections"]]
        assert {r.id for r in reqs} == {
            r["id"] for r in current["requirements"] if r["kind"] == "content"
        }
        repeated = client.post(base + "/rfp", files=files)
        assert repeated.json()["id"] == upload.json()["id"]
        login(beta_author)
        assert client.get(base + "/response-structure").status_code == 404
        assert client.get(base + "/requirements").status_code == 404
        assert client.post(base + "/rfp", files=files).status_code == 404
    finally:
        get_settings.cache_clear()


def test_a_word_rfp_is_read_like_a_pdf(client, db, login, alpha_author, tmp_path, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("USE_REAL_MODEL", "false")
    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        login(alpha_author)
        doc = client.post(
            "/documents", json={"title": "Synthetic proposal", "document_type": "tender_response"}
        ).json()["document_id"]
        docx = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.docx").read_bytes()
        files = {"file": ("beta.docx", docx, "application/octet-stream")}
        assert client.post(f"/documents/{doc}/rfp", files=files).status_code == 202
        assert run_one(db, HANDLERS).state == "succeeded"
        current = client.get(f"/documents/{doc}/requirements").json()
        assert current["notes"]["ignored_instruction_lines"] == 1
        assert all(r["source"]["page"] is None for r in current["requirements"])
        assert "4.2.1" in {r["clause"] for r in current["requirements"]}
    finally:
        get_settings.cache_clear()


def test_an_rfp_page_is_shown_with_the_clause_boxed(
    client, db, login, alpha_author, beta_author, tmp_path, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setenv("USE_REAL_MODEL", "false")
    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        login(alpha_author)
        doc = client.post(
            "/documents", json={"title": "Synthetic proposal", "document_type": "tender_response"}
        ).json()["document_id"]
        pdf = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.pdf").read_bytes()
        client.post(f"/documents/{doc}/rfp", files={"file": ("beta.pdf", pdf, "application/pdf")})
        run_one(db, HANDLERS)

        page = client.get(f"/documents/{doc}/rfp/pages/2?box=72,100,400,130")
        assert page.status_code == 200
        assert page.headers["content-type"] == "image/png"
        assert page.content.startswith(b"\x89PNG")
        assert client.get(f"/documents/{doc}/rfp/pages/99").status_code == 404
        assert client.get(f"/documents/{doc}/rfp/pages/2?box=1,2").status_code == 422

        login(beta_author)
        assert client.get(f"/documents/{doc}/rfp/pages/2").status_code == 404
    finally:
        get_settings.cache_clear()
