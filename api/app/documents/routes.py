"""Document routes: create from a template and list the org's documents."""

from fastapi import APIRouter, status

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.documents import service
from app.versions.schemas import CreateDocumentIn, DocumentOut, VersionOut

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=VersionOut, status_code=status.HTTP_201_CREATED)
def create_document(
    body: CreateDocumentIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.create_document(
        db, repos_dir, user, title=body.title, document_type=body.document_type
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(user: CurrentUser, db: DbSession) -> list[DocumentOut]:
    return service.list_documents(db, user)
