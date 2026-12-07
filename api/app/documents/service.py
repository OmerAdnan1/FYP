"""Create and list documents. A new document is a v1 Draft in a new Git repo."""

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.auth.models import Role
from app.auth.session import SessionUser
from app.documents import git_store, layout
from app.documents.models import Document
from app.errors import Forbidden
from app.export import templates
from app.versions import service as versions
from app.versions.models import DocumentVersion, EditEvent, VersionEvent
from app.versions.schemas import DocumentOut, VersionOut, VersionSummary
from app.versions.workflow import VersionState


def create_document(
    db: Session, repos_dir: Path, user: SessionUser, *, title: str, document_type: str
) -> VersionOut:
    if user.role != Role.AUTHOR:
        raise Forbidden("Only an author can create a document.")

    # The organization's own template for this kind of document, else the starter.
    template_ref = templates.pick(config.get_settings().templates_dir, user.org_id, document_type)
    files = layout.starter_files(
        title=title, document_type=document_type, template_ref=template_ref
    )
    document = Document(
        id=uuid.uuid4(),
        org_id=user.org_id,
        title=title,
        document_type=document_type,
        template_ref=template_ref,
        created_by=user.id,
    )
    path = versions.repo_path(repos_dir, user.org_id, document.id)
    head = git_store.create_repo(
        path, files, author=versions.git_author(user), message=f"create: {title}"
    )

    version = DocumentVersion(
        id=uuid.uuid4(),
        org_id=user.org_id,
        document_id=document.id,
        number=1,
        state=VersionState.DRAFT,
        head_sha=head,
        author_id=user.id,
    )
    db.add_all([document, version])
    db.flush()
    db.add_all(
        [
            VersionEvent(
                org_id=user.org_id,
                version_id=version.id,
                event="create",
                to_state=VersionState.DRAFT,
                user_id=user.id,
            ),
            EditEvent(
                org_id=user.org_id,
                version_id=version.id,
                commit_sha=head,
                kind="create",
                user_id=user.id,
            ),
        ]
    )
    db.commit()
    return versions.get_version(db, repos_dir, user, version.id)


def list_documents(db: Session, user: SessionUser) -> list[DocumentOut]:
    rows = db.execute(
        select(Document, DocumentVersion)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .where(Document.org_id == user.org_id)
        .order_by(Document.created_at.desc(), Document.id, DocumentVersion.number)
    ).all()
    documents: dict[uuid.UUID, DocumentOut] = {}
    for document, version in rows:
        if document.id not in documents:
            documents[document.id] = DocumentOut(
                id=document.id,
                title=document.title,
                document_type=document.document_type,
                template_ref=document.template_ref,
                versions=[],
            )
        documents[document.id].versions.append(
            VersionSummary(id=version.id, number=version.number, state=version.state)
        )
    return list(documents.values())
