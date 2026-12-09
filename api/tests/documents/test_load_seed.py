"""Loading a seed document folder into the app, through the same services the routes use."""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import load_session_user
from app.config import REPO_ROOT
from app.documents import load_seed
from app.versions import service as versions

SEED = REPO_ROOT / "seed" / "documents"

pytestmark = pytest.mark.usefixtures("pandoc")  # every save runs the format check


@pytest.mark.parametrize("name", ["alpha-tender", "alpha-managed-services"])
def test_a_seed_folder_becomes_a_draft_with_every_section(
    db: Session, repos_dir: Path, alpha_author: User, name: str
):
    user = load_session_user(db, alpha_author.id)

    loaded = load_seed.load(db, repos_dir, user, SEED / name)

    folder_titles = load_seed.section_titles(SEED / name)
    assert [section.title for section in loaded.sections] == folder_titles
    assert loaded.state == "draft"
    assert loaded.title == load_seed.read_title(SEED / name)
    # Every section was saved through the format check, so the whole draft passes it.
    content = versions.content_of(db, repos_dir, user, loaded.id)
    files = versions.git_store.read_files(content.path, content.sha)
    assert versions.format_problems(files) == []


def test_supplied_inputs_are_recorded_and_missing_ones_stay_missing(
    db: Session, repos_dir: Path, alpha_author: User
):
    user = load_session_user(db, alpha_author.id)

    loaded = load_seed.load(db, repos_dir, user, SEED / "alpha-managed-services")

    assert loaded.inputs["monthly_service_fee"]["value"] == "2,450,000"
    assert loaded.inputs["monthly_service_fee"]["supplied_by"] == str(alpha_author.id)
    assert "transition_fee" not in loaded.inputs  # null in the seed: INPUT NEEDED


def test_pictures_are_uploaded_and_the_sections_point_at_them(
    db: Session, repos_dir: Path, alpha_author: User
):
    user = load_session_user(db, alpha_author.id)

    loaded = load_seed.load(db, repos_dir, user, SEED / "alpha-managed-services")

    assert len(loaded.assets) == 1
    figure = next(s for s in loaded.sections if s.title == "Transition plan")
    assert f"]({loaded.assets[0]})" in figure.source
