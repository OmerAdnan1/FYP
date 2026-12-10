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
        repeated = client.post(base + "/rfp", files=files)
        assert repeated.json()["id"] == upload.json()["id"]
        login(beta_author)
        assert client.get(base + "/requirements").status_code == 404
        assert client.post(base + "/rfp", files=files).status_code == 404
    finally:
        get_settings.cache_clear()
