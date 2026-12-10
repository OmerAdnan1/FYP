"""Counterpart routes. The organization comes from the session, never from the request."""

from fastapi import APIRouter, status

from app.auth.session import CurrentUser
from app.counterparts import service
from app.db import DbSession
from quorum_contracts.counterparts import Counterpart, CounterpartCreate

router = APIRouter(prefix="/counterparts", tags=["counterparts"])


@router.get("", response_model=list[Counterpart])
def list_counterparts(user: CurrentUser, db: DbSession) -> list[Counterpart]:
    return service.list_counterparts(db, user)


@router.post("", response_model=Counterpart, status_code=status.HTTP_201_CREATED)
def add_counterpart(body: CounterpartCreate, user: CurrentUser, db: DbSession) -> Counterpart:
    return service.add_counterpart(db, user, body)
