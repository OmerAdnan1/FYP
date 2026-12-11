"""Generate through the API and the worker, on fakes (M7 plan phase 6)."""

import json
import logging
import threading
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import load_session_user
from app.documents import git_store
from app.errors import FormatProblems
from app.generation import service as generation
from app.generation.models import GenerationRun
from app.jobs import service as jobs
from app.jobs.models import Job
from app.versions import service as versions
from quorum_engine.drafting.fake import SENTENCE
from quorum_engine.llm import ModelRefused, ModelTimeout

pytestmark = pytest.mark.usefixtures("pandoc", "folders")

HANDLERS = {generation.JOB_KIND: generation.run_generate_job}
TENDER_TITLES = [
    "Introduction",
    "Service desk",
    "Field support",
    "Monitoring and security",
    "Onboarding",
    "Commercials",
    "Summary",
]


@pytest.fixture
def folders(monkeypatch, repos_dir: Path) -> None:
    monkeypatch.setattr(generation, "_repos_dir", lambda: repos_dir)


def create(client: TestClient, document_type: str = "tender_response") -> dict:
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": document_type}
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    return create(client)


def generate(client: TestClient, draft: dict):
    return client.post(f"/documents/{draft['document_id']}/generate")


def generate_and_run(client: TestClient, db: Session, draft: dict) -> dict:
    response = generate(client, draft)
    assert response.status_code == 202, response.text
    jobs.run_one(db, HANDLERS)
    return client.get(f"/jobs/{response.json()['id']}").json()


def history(client: TestClient, draft: dict) -> list[str]:
    return [c["message"] for c in client.get(f"/versions/{draft['id']}/history").json()]


# --- the main path -----------------------------------------------------------------------


def test_generate_fills_an_empty_draft_in_one_ai_commit(
    client: TestClient, db: Session, draft: dict, repos_dir: Path, alpha_author: User
):
    job = generate_and_run(client, db, draft)

    assert job["state"] == "succeeded", job
    version = client.get(f"/versions/{draft['id']}").json()
    assert version["head_sha"] == job["result"]["head_sha"]
    assert [s["title"] for s in version["sections"]] == TENDER_TITLES
    assert history(client, draft) == [
        "ai: first draft (7 sections)",
        "create: Response to Beta RFP",
    ]
    content = versions.content_of(
        db, repos_dir, load_session_user(db, alpha_author.id), uuid.UUID(draft["id"])
    )
    files = git_store.read_files(content.path, content.sha)
    desk = next(s for s in version["sections"] if s["title"] == "Service desk")
    claims = json.loads(files[f"claims/{desk['key']}.json"])["claims"]
    assert claims[0]["state"] == "supported"
    assert claims[0]["evidence"][0]["evidence_id"] == "fake-support-sla#p1"


def test_coverage_reports_every_requirement(client: TestClient, db: Session, draft: dict):
    generate_and_run(client, db, draft)

    coverage = client.get(f"/documents/{draft['document_id']}/coverage").json()

    assert coverage["version_id"] == draft["id"]
    assert len(coverage["requirements"]) == 10
    assert coverage["counts"]["not_applicable"] == 1
    assert coverage["counts"]["supported"] >= 1
    assert coverage["counts"]["gap"] >= 1  # commercials: no company evidence in the fakes


def test_a_section_without_evidence_gets_a_gap_not_a_claim(
    client: TestClient, db: Session, draft: dict
):
    generate_and_run(client, db, draft)

    version = client.get(f"/versions/{draft['id']}").json()
    commercials = next(s for s in version["sections"] if s["title"] == "Commercials")
    assert '{{< gap "' in commercials["source"]
    assert SENTENCE not in commercials["source"]


def test_a_proposal_uses_the_proposal_outline_and_no_requirements(
    client: TestClient, db: Session, alpha_author: User, login
):
    login(alpha_author)
    proposal = create(client, "proposal")

    job = generate_and_run(client, db, proposal)

    assert job["state"] == "succeeded", job
    coverage = client.get(f"/documents/{proposal['document_id']}/coverage").json()
    assert coverage["requirements"] == []


# --- refusals ------------------------------------------------------------------------------


def test_a_second_generate_is_refused_because_the_draft_has_content(
    client: TestClient, db: Session, draft: dict
):
    generate_and_run(client, db, draft)

    assert generate(client, draft).status_code == 409


def test_a_draft_a_person_has_written_in_is_never_overwritten(client: TestClient, draft: dict):
    key = draft["sections"][0]["key"]
    saved = client.put(
        f"/versions/{draft['id']}/sections/{key}",
        json={
            "content": f"## Introduction {{#sec-{key[2:]}}}\n\nOur own words.\n",
            "expected_head": draft["head_sha"],
        },
    )
    assert saved.status_code == 200, saved.text

    assert generate(client, draft).status_code == 409


def test_asking_twice_before_it_runs_gives_the_same_job(client: TestClient, draft: dict):
    first = generate(client, draft).json()
    second = generate(client, draft).json()

    assert first["id"] == second["id"]


def test_a_reviewer_cannot_generate(client: TestClient, draft: dict, alpha_reviewer: User, login):
    login(alpha_reviewer)

    assert generate(client, draft).status_code == 403


# --- organizations (rule 1) ---------------------------------------------------------------


def test_another_organization_gets_404_for_generate_coverage_and_job(
    client: TestClient, db: Session, draft: dict, beta_author: User, login
):
    job = generate_and_run(client, db, draft)
    login(beta_author)

    assert generate(client, draft).status_code == 404
    assert client.get(f"/documents/{draft['document_id']}/coverage").status_code == 404
    assert client.get(f"/jobs/{job['id']}").status_code == 404


# --- failures commit nothing ------------------------------------------------------------


def test_a_person_editing_during_generation_fails_the_job_and_commits_nothing(
    client: TestClient, db: Session, draft: dict, repos_dir: Path, alpha_author: User, monkeypatch
):
    real_draft_all = generation._draft_all
    key = draft["sections"][0]["key"]

    def draft_while_the_author_saves(*args, **kwargs):
        results = real_draft_all(*args, **kwargs)
        # The author saves a section while the writers were busy: the head moves.
        versions.save_section(
            db,
            repos_dir,
            load_session_user(db, alpha_author.id),
            uuid.UUID(draft["id"]),
            key=key,
            content=f"## Introduction {{#sec-{key[2:]}}}\n\nTyped by a person.\n",
            expected_head=draft["head_sha"],
        )
        return results

    monkeypatch.setattr(generation, "_draft_all", draft_while_the_author_saves)

    job = generate_and_run(client, db, draft)

    assert (job["state"], job["error_code"]) == ("failed", "head_moved")
    assert history(client, draft) == ["edit: Introduction", "create: Response to Beta RFP"]
    runs = select(GenerationRun).where(GenerationRun.version_id == uuid.UUID(draft["id"]))
    assert db.scalars(runs).first() is None  # this draft only: e2e runs leave rows in dev DBs


def test_a_format_failure_at_commit_is_not_retried(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    def refused(*args, **kwargs):
        raise FormatProblems([])

    monkeypatch.setattr(generation.versions, "apply_changes", refused)

    job = generate_and_run(client, db, draft)

    assert (job["state"], job["error_code"], job["attempts"]) == ("failed", "format_problems", 1)


def test_the_first_writer_error_stops_the_sections_not_started(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    release = threading.Event()
    calls = []

    class FailingModel:
        def complete_json(self, system, user, schema):
            calls.append(1)
            if len(calls) > 1:
                release.wait(timeout=2)  # keep the other workers busy
            raise ModelRefused("gpt-test")

    monkeypatch.setattr(generation, "get_llm", lambda: FailingModel())
    workers = generation.config.get_settings().generation_parallel_sections

    job = generate_and_run(client, db, draft)
    release.set()

    assert (job["state"], job["error_code"]) == ("queued", "model_refused")
    # The busy workers, plus at most one picked up before the cancel; never all 9 sections.
    assert workers <= len(calls) <= workers + 1


def test_a_model_timeout_is_retried_later(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    class SlowModel:
        def complete_json(self, system, user, schema):
            raise ModelTimeout("gpt-test")

    monkeypatch.setattr(generation, "get_llm", lambda: SlowModel())

    job = generate_and_run(client, db, draft)

    assert (job["state"], job["error_code"], job["attempts"]) == ("queued", "model_timeout", 1)
    assert history(client, draft) == ["create: Response to Beta RFP"]


def test_without_fakes_missing_modules_fail_clearly_and_nothing_is_supported(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    settings = generation.config.get_settings()
    monkeypatch.setattr(settings, "use_fakes", False)
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("test-key"))

    job = generate_and_run(client, db, draft)

    assert (job["state"], job["error_code"]) == ("failed", "requirements_unavailable")
    assert history(client, draft) == ["create: Response to Beta RFP"]


# --- safe to repeat, and quiet logs ---------------------------------------------------


def test_running_the_job_again_returns_the_same_result(
    client: TestClient, db: Session, draft: dict, alpha_author: User
):
    job = generate_and_run(client, db, draft)
    row = db.get(Job, uuid.UUID(job["id"]))

    again = generation.run_generate_job(db, row, load_session_user(db, alpha_author.id))

    assert again == job["result"]
    assert history(client, draft)[0] == "ai: first draft (7 sections)"
    assert len(history(client, draft)) == 2


def test_logs_hold_no_document_text(client: TestClient, db: Session, draft: dict, caplog):
    with caplog.at_level(logging.DEBUG):
        generate_and_run(client, db, draft)

    text = "\n".join(record.getMessage() for record in caplog.records)
    assert SENTENCE not in text
    assert "service desk that staff can reach" not in text  # requirement text
    assert "every contact becomes a ticket" not in text  # evidence text


def test_generate_uses_the_uploaded_beta_outline(client, db, draft, tmp_path, monkeypatch):
    from app.config import get_settings
    from app.jobs.worker import HANDLERS as worker_handlers

    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        seed = Path("seed/rfp/beta-rfp-2026-21")
        pdf = (seed / "beta-rfp-2026-21.pdf").read_bytes()
        response = client.post(
            f"/documents/{draft['document_id']}/rfp", files={"file": ("beta.pdf", pdf)}
        )
        assert response.status_code == 202
        assert jobs.run_one(db, worker_handlers).state == "succeeded"
        assert generate_and_run(client, db, draft)["state"] == "succeeded"
        current = client.get(f"/versions/{draft['id']}").json()
        key = json.loads((seed / "structure-key.json").read_text())
        assert [s["title"] for s in current["sections"]] == [s["title"] for s in key["sections"]]
    finally:
        get_settings.cache_clear()
