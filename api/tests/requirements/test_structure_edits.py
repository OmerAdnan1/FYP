from pathlib import Path

from app.jobs.service import run_one
from app.jobs.worker import HANDLERS


def test_structure_revision_preserves_original_and_controls_generation(
    client, db, login, alpha_author, alpha_reviewer, beta_author, repos_dir, monkeypatch, tmp_path
):
    from sqlalchemy import select

    from app.auth.models import User
    from app.config import get_settings
    from app.generation import service as generation
    from app.requirements.models import StructureRevision

    monkeypatch.setenv("RFP_DIR", str(tmp_path))
    monkeypatch.setattr(generation, "_repos_dir", lambda: repos_dir)
    get_settings.cache_clear()
    try:
        login(alpha_author)
        draft = client.post(
            "/documents", json={"title": "Synthetic tender", "document_type": "tender_response"}
        ).json()
        base = f"/documents/{draft['document_id']}"
        path = base + "/response-structure"
        pdf = Path("seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.pdf").read_bytes()
        assert client.post(base + "/rfp", files={"file": ("beta.pdf", pdf)}).status_code == 202
        assert run_one(db, HANDLERS).state == "succeeded"
        original = client.get(path).json()
        sections = original["sections"]
        sections = [sections[0], sections[2], sections[1], *sections[3:]]
        payload = {
            "expected_head": original["head"],
            "sections": sections,
            "rules": original["rules"],
        }
        login(beta_author)
        assert client.put(path, json=payload).status_code == 404
        login(alpha_reviewer)
        assert client.put(path, json=payload).status_code == 403
        colleague = User(
            org_id=alpha_author.org_id,
            role=alpha_author.role,
            name="Second author",
            email="second@author.example",
        )
        db.add(colleague)
        db.flush()
        login(colleague)
        assert client.put(path, json=payload).status_code == 403
        login(alpha_author)
        saved = client.put(path, json=payload)
        assert saved.status_code == 200
        assert client.put(path, json=payload).status_code == 409
        assert client.get(path + "?view=original").json() == original
        assert client.get(path).json() == saved.json()
        assert client.get(base + "/requirements").json()["structure"] == saved.json()
        first = saved.json()
        sections = [
            {**part, "title": "Updated service desk"} if i == 1 else part
            for i, part in enumerate(sections)
        ]
        payload.update(
            expected_head=first["head"],
            sections=sections,
            rules=[{"id": "manual", "topic": "other", "text": "Supply the signed form."}],
        )
        second = client.put(path, json=payload)
        assert second.status_code == 200
        assert second.json()["rules"][0]["origin"] == "added"
        assert second.json()["sections"][1]["source"] is None
        assert client.get(path + "?view=original").json() == original
        revisions = db.scalars(
            select(StructureRevision)
            .where(
                StructureRevision.org_id == alpha_author.org_id,
                StructureRevision.set_id == original["head"],
            )
            .order_by(StructureRevision.revision)
        ).all()
        assert [r.revision for r in revisions] == [1, 2]
        assert revisions[0].data["sections"] == first["sections"]
        assert all(r.author_id == alpha_author.id for r in revisions)
        assert client.post(base + "/generate").status_code == 202
        assert run_one(db, HANDLERS).state == "succeeded"
        version = client.get(f"/versions/{draft['id']}").json()
        assert [s["title"] for s in version["sections"]] == [s["title"] for s in sections]
    finally:
        get_settings.cache_clear()


def test_an_author_can_map_a_group_add_a_section_and_remove_a_rule():
    from uuid import uuid4

    from app.requirements.structure_edits import Edit, edited_snapshot

    old = {"sections": [], "rules": [{"id": "rule1", "topic": "other", "text": "Old rule"}]}
    change = Edit(
        expected_head=uuid4(),
        rules=[],
        sections=[{"id": "s1", "title": "Operations", "kind": "section", "group_ids": ["g1"]}],
    )
    result = edited_snapshot(old, change, {"g1"})
    assert result["rules"] == []
    [added] = result["sections"]
    assert (added["origin"], added["source"], added["group_ids"]) == ("added", None, ["g1"])
    assert len(old["rules"]) == 1
