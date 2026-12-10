from typing import Annotated

from fastapi import APIRouter, Path, Query, Response
from pydantic import StringConstraints

from app.auth.session import CurrentUser
from app.memory_adapter import service
from app.memory_adapter.schemas import Capabilities, Evidence, EvidenceQuery

router = APIRouter(prefix="/memory", tags=["memory"])


@router.post("/search")
def search(query: EvidenceQuery, user: CurrentUser) -> list[Evidence]:
    return service.search(user, query)


@router.get("/evidence")
def evidence(
    ids: Annotated[
        list[Annotated[str, StringConstraints(min_length=1, max_length=256)]], Query(max_length=100)
    ],
    user: CurrentUser,
) -> list[Evidence]:
    return service.get_evidence(user, ids)


@router.get(
    "/evidence/{evidence_id}/page.png",
    responses={200: {"content": {"image/png": {}}}},
    response_class=Response,
)
def page_image(
    evidence_id: Annotated[str, Path(min_length=1, max_length=256)], user: CurrentUser
) -> Response:
    return Response(service.page_image(user, evidence_id), media_type="image/png")


@router.get("/capabilities")
def capabilities(user: CurrentUser) -> Capabilities:
    return service.capabilities()
