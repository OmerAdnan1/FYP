"""Suggestions through the API and the worker, on fakes (M10 plan phase 3)."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import load_session_user
from app.jobs import service as jobs
from app.jobs.models import Job
from app.suggestions import service as suggestions
from app.suggestions.models import Suggestion
from quorum_engine.drafting.fake import SENTENCE
from quorum_engine.llm import ModelTimeout

pytestmark = pytest.mark.usefixtures("pandoc", "folders")

HANDLERS = {suggestions.JOB_KIND: suggestions.run_suggest_job}
ONBOARDING = "We send laptops early. Staff meet a buddy on day one."
PASSAGE = "We send laptops early."
COMMERCIALS = "Our prices are fair."


@pytest.fixture
def folders(monkeypatch, repos_dir: Path) -> None:
    monkeypatch.setattr(suggestions, "_repos_dir", lambda: repos_dir)


def put_section(client: TestClient, version: dict, key: str, title: str, body: str) -> dict:
    content = f"## {title} {{#sec-{key.removeprefix('s-')}}}\n\n{body}\n"
    response = client.put(
        f"/versions/{version['id']}/sections/{key}",
        json={"content": content, "expected_head": version["head_sha"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    """A draft with two sections: one the fake Memory has evidence for, one it hasn't."""
    login(alpha_author)
    created = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert created.status_code == 201, created.text
    version = created.json()
    response = client.put(
        f"/versions/{version['id']}/order",
        json={
            "expected_head": version["head_sha"],
            "sections": [{"title": "Onboarding"}, {"title": "Commercials"}],
        },
    )
    assert response.status_code == 200, response.text
    version = response.json()
    onboarding, commercials = (s["key"] for s in version["sections"])
    version = put_section(client, version, onboarding, "Onboarding", ONBOARDING)
    return put_section(client, version, commercials, "Commercials", COMMERCIALS)


def key_of(draft: dict, title: str) -> str:
    return next(s["key"] for s in draft["sections"] if s["title"] == title)


def source_of(draft: dict, key: str) -> str:
    return next(s["source"] for s in draft["sections"] if s["key"] == key)


def passage_target(draft: dict, passage: str = PASSAGE) -> dict:
    key = key_of(draft, "Onboarding")
    start = source_of(draft, key).index(passage)
    return {"section_key": key, "passage": {"start": start, "end": start + len(passage)}}


def ask(client: TestClient, draft: dict, targets: list[dict], instruction="Be more formal."):
    return client.post(
        f"/versions/{draft['id']}/suggestions",
        json={"instruction": instruction, "head_sha": draft["head_sha"], "targets": targets},
    )


def ask_and_run(client: TestClient, db: Session, draft: dict, targets: list[dict]) -> list:
    response = ask(client, draft, targets)
    assert response.status_code == 202, response.text
    jobs.run_one(db, HANDLERS)
    request_id = response.json()["request_id"]
    listed = client.get(f"/versions/{draft['id']}/suggestions", params={"request_id": request_id})
    assert listed.status_code == 200, listed.text
    return listed.json()


def history(client: TestClient, draft: dict) -> list[str]:
    return [c["message"] for c in client.get(f"/versions/{draft['id']}/history").json()]


def current(client: TestClient, draft: dict) -> dict:
    return client.get(f"/versions/{draft['id']}").json()


# --- the main path -----------------------------------------------------------------------


def test_a_passage_suggestion_is_proposed_and_changes_nothing_until_accepted(
    client: TestClient, db: Session, draft: dict
):
    before = history(client, draft)

    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])

    assert proposal["state"] == "ready"
    assert proposal["scope"] == "passage"
    assert proposal["original"] == PASSAGE
    assert proposal["proposed"] == SENTENCE
    assert [c["state"] for c in proposal["claims"]] == ["supported"]
    assert history(client, draft) == before  # rule 9: nothing written yet


def test_accepting_makes_one_suggestion_commit(client: TestClient, db: Session, draft: dict):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])

    response = client.post(f"/suggestions/{proposal['id']}/accept")

    assert response.status_code == 200, response.text
    assert response.json()["suggestion"]["state"] == "accepted"
    assert history(client, draft)[0] == f"suggestion accepted: {proposal['id']}"
    key = key_of(draft, "Onboarding")
    source = source_of(current(client, draft), key)
    assert SENTENCE in source
    assert "Staff meet a buddy on day one." in source
    assert PASSAGE not in source


def test_rejecting_writes_nothing(client: TestClient, db: Session, draft: dict):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])
    before = history(client, draft)

    response = client.post(f"/suggestions/{proposal['id']}/reject")

    assert response.status_code == 200, response.text
    assert response.json()["state"] == "rejected"
    assert history(client, draft) == before
    assert client.post(f"/suggestions/{proposal['id']}/accept").status_code == 409


def test_a_whole_section_suggestion_rewrites_the_body(client: TestClient, db: Session, draft: dict):
    key = key_of(draft, "Onboarding")

    [proposal] = ask_and_run(client, db, draft, [{"section_key": key}])

    assert proposal["scope"] == "section"
    assert proposal["original"] == ONBOARDING
    client.post(f"/suggestions/{proposal['id']}/accept")
    source = source_of(current(client, draft), key)
    assert source == f"## Onboarding {{#sec-{key.removeprefix('s-')}}}\n\n{SENTENCE}\n"


def test_whole_document_gives_one_proposal_per_ticked_section_accepted_one_by_one(
    client: TestClient, db: Session, draft: dict
):
    targets = [{"section_key": s["key"]} for s in draft["sections"]]

    proposals = ask_and_run(client, db, draft, targets)

    assert sorted(p["section_key"] for p in proposals) == sorted(t["section_key"] for t in targets)
    assert all(p["state"] == "ready" for p in proposals)
    first, second = proposals
    assert client.post(f"/suggestions/{first['id']}/accept").status_code == 200
    # Accepting one moved the head; the other is still good, because its text is unchanged.
    assert client.post(f"/suggestions/{second['id']}/accept").status_code == 200
    assert history(client, draft)[:2] == [
        f"suggestion accepted: {second['id']}",
        f"suggestion accepted: {first['id']}",
    ]


def test_a_proposal_whose_text_changed_is_stale(client: TestClient, db: Session, draft: dict):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])
    key = key_of(draft, "Onboarding")
    put_section(client, current(client, draft), key, "Onboarding", "Completely new text.")

    response = client.post(f"/suggestions/{proposal['id']}/accept")

    assert response.status_code == 409
    assert "suggestion_stale" in response.text
    listed = client.get(f"/versions/{draft['id']}/suggestions").json()
    assert listed[0]["state"] == "stale"


def test_a_section_without_evidence_gets_a_gap_proposal(
    client: TestClient, db: Session, draft: dict
):
    key = key_of(draft, "Commercials")

    [proposal] = ask_and_run(client, db, draft, [{"section_key": key}])

    assert proposal["state"] == "ready"
    assert "{{< gap" in proposal["proposed"]
    assert proposal["claims"] == []


# --- the Job -----------------------------------------------------------------------------


def test_a_model_failure_on_one_target_does_not_fail_the_others(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    real = suggestions.rewrite_text

    def flaky(llm, checker, *, key, **kwargs):
        if key == key_of(draft, "Commercials"):
            raise ModelTimeout("slow")
        return real(llm, checker, key=key, **kwargs)

    monkeypatch.setattr(suggestions, "rewrite_text", flaky)
    targets = [{"section_key": s["key"]} for s in draft["sections"]]

    proposals = ask_and_run(client, db, draft, targets)

    states = {p["section_key"]: (p["state"], p["failure_code"]) for p in proposals}
    assert states[key_of(draft, "Onboarding")] == ("ready", None)
    assert states[key_of(draft, "Commercials")] == ("failed", "model_timeout")


def test_a_retried_job_does_not_redo_finished_proposals(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    response = ask(client, draft, [passage_target(draft)])
    jobs.run_one(db, HANDLERS)
    job = db.get(Job, uuid.UUID(response.json()["job"]["id"]))
    calls = []
    monkeypatch.setattr(suggestions, "rewrite_text", lambda *a, **k: calls.append(1))

    suggestions.run_suggest_job(db, job, load_session_user(db, job.created_by))

    assert calls == []


def test_the_text_changing_before_the_job_runs_makes_the_proposal_stale(
    client: TestClient, db: Session, draft: dict
):
    response = ask(client, draft, [passage_target(draft)])
    key = key_of(draft, "Onboarding")
    put_section(client, current(client, draft), key, "Onboarding", "Other text entirely.")

    jobs.run_one(db, HANDLERS)

    rows = db.scalars(
        select(Suggestion).where(Suggestion.request_id == uuid.UUID(response.json()["request_id"]))
    ).all()
    assert [row.state for row in rows] == ["stale"]


# --- what the request may ask for --------------------------------------------------------


def test_only_one_request_runs_per_version_at_a_time(client: TestClient, draft: dict):
    assert ask(client, draft, [passage_target(draft)]).status_code == 202

    response = ask(client, draft, [passage_target(draft)])

    assert response.status_code == 409
    assert "suggestion_running" in response.text


def test_a_moved_head_is_refused(client: TestClient, draft: dict):
    stale = {**draft, "head_sha": "0" * 40}

    assert ask(client, stale, [passage_target(draft)]).status_code == 409


@pytest.mark.parametrize(
    "target",
    [
        {"section_key": "s-00000000"},  # no such section
        {"section_key": "KEY", "passage": {"start": 0, "end": 5}},  # the heading
        {"section_key": "KEY", "passage": {"start": 30, "end": 20}},  # backwards
    ],
)
def test_bad_targets_are_refused(client: TestClient, draft: dict, target: dict):
    key = key_of(draft, "Onboarding")
    target = {**target, "section_key": target["section_key"].replace("KEY", key)}

    assert ask(client, draft, [target]).status_code == 422


def test_the_same_section_twice_is_refused(client: TestClient, draft: dict):
    key = key_of(draft, "Onboarding")

    assert ask(client, draft, [{"section_key": key}, {"section_key": key}]).status_code == 422


@pytest.mark.parametrize("instruction", ["", "x" * 1001])
def test_the_instruction_length_is_limited(client: TestClient, draft: dict, instruction: str):
    response = ask(client, draft, [passage_target(draft)], instruction=instruction)

    assert response.status_code == 422


def test_a_reviewer_cannot_ask_or_accept(
    client: TestClient, db: Session, draft: dict, alpha_reviewer: User, login
):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])
    login(alpha_reviewer)

    assert ask(client, draft, [passage_target(draft)]).status_code == 403
    assert client.post(f"/suggestions/{proposal['id']}/accept").status_code == 403
    assert client.post(f"/suggestions/{proposal['id']}/reject").status_code == 403
    # Reading them is fine: the reviewer sees what was proposed.
    assert client.get(f"/versions/{draft['id']}/suggestions").status_code == 200


def test_a_submitted_version_takes_no_suggestions(client: TestClient, db: Session, draft: dict):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])
    submitted = client.post(
        f"/versions/{draft['id']}/submit",
        json={"expected_head": current(client, draft)["head_sha"]},
    )
    assert submitted.status_code == 200, submitted.text

    # The head the author loaded before submitting; the state check comes first.
    assert ask(client, draft, [passage_target(draft)]).status_code == 409
    assert client.post(f"/suggestions/{proposal['id']}/accept").status_code == 409


def test_another_organization_gets_404(
    client: TestClient, db: Session, draft: dict, beta_author: User, login
):
    [proposal] = ask_and_run(client, db, draft, [passage_target(draft)])
    login(beta_author)

    assert ask(client, draft, [passage_target(draft)]).status_code == 404
    assert client.get(f"/versions/{draft['id']}/suggestions").status_code == 404
    assert client.post(f"/suggestions/{proposal['id']}/accept").status_code == 404
    assert client.post(f"/suggestions/{proposal['id']}/reject").status_code == 404
