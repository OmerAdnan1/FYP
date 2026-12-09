from pathlib import Path

import pytest

from app.documents import git_store
from app.documents.git_store import Author

ALICE = Author(user_id="u-alice", name="Alice Author")
FILES = {
    "document.qmd": b"---\ntitle: Example\n---\n",
    "sections/s-4f1c.qmd": b"## Timeline {#sec-timeline}\n",
}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "org-a" / "doc-1.git"
    git_store.create_repo(path, FILES, author=ALICE, message="create: Example")
    return path


def test_create_repo_makes_a_bare_repo_with_one_commit_on_draft(repo: Path):
    files = git_store.read_files(repo, git_store.DRAFT)

    assert files == FILES
    assert [c.message for c in git_store.history(repo, git_store.DRAFT)] == ["create: Example"]


def test_create_repo_refuses_an_existing_path(repo: Path):
    with pytest.raises(git_store.RepoExists):
        git_store.create_repo(repo, FILES, author=ALICE, message="again")


def test_commit_changes_adds_updates_and_deletes_files(repo: Path):
    head = git_store.draft_head(repo)

    git_store.commit_changes(
        repo,
        expected_head=head,
        changes={
            "sections/s-4f1c.qmd": b"## Timeline v2 {#sec-timeline}\n",
            "sections/s-9a07.qmd": b"## Team {#sec-team}\n",
            "document.qmd": None,
        },
        author=ALICE,
        message="edit: Timeline",
    )

    files = git_store.read_files(repo, git_store.DRAFT)
    assert files == {
        "sections/s-4f1c.qmd": b"## Timeline v2 {#sec-timeline}\n",
        "sections/s-9a07.qmd": b"## Team {#sec-team}\n",
    }


def test_every_save_is_one_commit_in_history(repo: Path):
    for number in range(1, 5):
        git_store.commit_changes(
            repo,
            expected_head=git_store.draft_head(repo),
            changes={"sections/s-4f1c.qmd": f"## Edit {number}\n".encode()},
            author=ALICE,
            message=f"edit: {number}",
        )

    messages = [c.message for c in git_store.history(repo, git_store.DRAFT)]
    assert messages == ["edit: 4", "edit: 3", "edit: 2", "edit: 1", "create: Example"]
    assert git_store.history(repo, git_store.DRAFT)[0].author_id == "u-alice"


def test_save_with_a_stale_head_is_refused(repo: Path):
    old_head = git_store.draft_head(repo)
    git_store.commit_changes(
        repo,
        expected_head=old_head,
        changes={"a.qmd": b"first"},
        author=ALICE,
        message="edit: first",
    )

    with pytest.raises(git_store.StaleHead):
        git_store.commit_changes(
            repo,
            expected_head=old_head,
            changes={"a.qmd": b"second"},
            author=ALICE,
            message="edit: second",
        )
    assert git_store.read_files(repo, git_store.DRAFT)["a.qmd"] == b"first"


def test_submit_tags_the_head_and_removes_the_draft_branch(repo: Path):
    head = git_store.draft_head(repo)

    tagged = git_store.submit(repo, version_number=1, expected_head=head)

    assert tagged == head
    assert git_store.tag_target(repo, 1) == head
    assert git_store.draft_head(repo) is None
    assert git_store.read_files(repo, git_store.tag_name(1)) == FILES


def test_saving_after_submit_is_refused(repo: Path):
    head = git_store.draft_head(repo)
    git_store.submit(repo, version_number=1, expected_head=head)

    with pytest.raises(git_store.NoDraft):
        git_store.commit_changes(
            repo, expected_head=head, changes={"a.qmd": b"x"}, author=ALICE, message="edit"
        )


def test_an_existing_tag_is_never_moved(repo: Path):
    git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))
    git_store.start_draft(repo, from_version=1)
    git_store.commit_changes(
        repo,
        expected_head=git_store.draft_head(repo),
        changes={"a.qmd": b"x"},
        author=ALICE,
        message="edit",
    )

    with pytest.raises(git_store.TagExists):
        git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))


def test_new_draft_from_a_version_keeps_its_history(repo: Path):
    v1 = git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))

    head = git_store.start_draft(repo, from_version=1)
    git_store.commit_changes(
        repo,
        expected_head=head,
        changes={"sections/s-4f1c.qmd": b"## Timeline v2\n"},
        author=ALICE,
        message="edit: Timeline",
    )

    assert head == v1
    messages = [c.message for c in git_store.history(repo, git_store.DRAFT)]
    assert messages == ["edit: Timeline", "create: Example"]
    # The submitted version is unchanged.
    assert git_store.read_files(repo, git_store.tag_name(1)) == FILES


def test_only_one_draft_at_a_time(repo: Path):
    git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))
    git_store.start_draft(repo, from_version=1)

    with pytest.raises(git_store.DraftExists):
        git_store.start_draft(repo, from_version=1)


def test_start_draft_from_a_missing_version_fails(repo: Path):
    git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))

    with pytest.raises(git_store.NotFound):
        git_store.start_draft(repo, from_version=7)


def test_read_files_at_an_unknown_ref_fails(repo: Path):
    with pytest.raises(git_store.NotFound):
        git_store.read_files(repo, "v9")


@pytest.mark.parametrize("bad_path", ["../escape.qmd", "/abs.qmd", "a/../b.qmd", "a\\b.qmd", ""])
def test_unsafe_file_paths_are_rejected(tmp_path: Path, bad_path: str):
    with pytest.raises(ValueError):
        git_store.create_repo(tmp_path / "x.git", {bad_path: b"x"}, author=ALICE, message="m")


def test_verify_tag_detects_a_mismatch(repo: Path):
    head = git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))

    assert git_store.verify_tag(repo, 1, head) is True
    assert git_store.verify_tag(repo, 1, "0" * 40) is False
    assert git_store.verify_tag(repo, 2, head) is False


def _save(repo: Path, text: bytes) -> str:
    return git_store.commit_changes(
        repo,
        expected_head=git_store.draft_head(repo),
        changes={"sections/s-4f1c.qmd": text},
        author=ALICE,
        message="edit: Timeline",
    )


def test_main_does_not_exist_until_a_version_is_approved(repo: Path):
    _save(repo, b"## Timeline\n\nEdited.\n")
    git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))

    assert git_store.approved_head(repo) is None


def test_approving_points_main_at_the_version_and_edits_stay_on_draft(repo: Path):
    v1 = git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))

    assert git_store.publish_approved(repo, version_number=1) == v1
    git_store.start_draft(repo, from_version=1)
    _save(repo, b"## Timeline\n\nWork in progress.\n")

    assert git_store.approved_head(repo) == v1
    assert git_store.read_files(repo, "main") == FILES


def test_approving_a_later_version_moves_main(repo: Path):
    git_store.submit(repo, version_number=1, expected_head=git_store.draft_head(repo))
    git_store.publish_approved(repo, version_number=1)
    git_store.start_draft(repo, from_version=1)
    _save(repo, b"## Timeline\n\nVersion two.\n")
    v2 = git_store.submit(repo, version_number=2, expected_head=git_store.draft_head(repo))

    git_store.publish_approved(repo, version_number=2)

    assert git_store.approved_head(repo) == v2
    assert git_store.publish_approved(repo, version_number=2) == v2  # safe to repeat


def test_publishing_a_missing_version_fails(repo: Path):
    with pytest.raises(git_store.NotFound):
        git_store.publish_approved(repo, version_number=7)


def test_version_tags_lists_only_version_tags(repo: Path):
    head = git_store.draft_head(repo)
    git_store.submit(repo, version_number=1, expected_head=head)
    git_store._open(repo).references.create("refs/tags/release", head)

    assert git_store.version_tags(repo) == {1: head}


def test_undo_submit_brings_the_draft_back_and_drops_the_tag(repo: Path):
    head = git_store.draft_head(repo)
    git_store.submit(repo, version_number=1, expected_head=head)

    assert git_store.undo_submit(repo, version_number=1) == head
    assert git_store.draft_head(repo) == head
    assert git_store.tag_target(repo, 1) is None


def test_undo_submit_refuses_when_a_draft_exists(repo: Path):
    with pytest.raises(git_store.DraftExists):
        git_store.undo_submit(repo, version_number=1)
