"""Who is calling: the user and organization come only from the signed session cookie.

Routes take `CurrentUser` and use `user.org_id` for every query (AGENTS.md rule 1),
never an org id from the request.
"""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.db import DbSession

SESSION_USER_KEY = "user_id"


@dataclass(frozen=True)
class SessionUser:
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str
    name: str
    email: str
    role: str


def get_current_user(request: Request, db: DbSession) -> SessionUser:
    user_id = _parse_uuid(request.session.get(SESSION_USER_KEY))
    user = load_session_user(db, user_id) if user_id is not None else None
    if user is None:
        # Unknown or deleted user: drop the stale session instead of trusting it.
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    return user


def load_session_user(db: Session, user_id: uuid.UUID) -> SessionUser | None:
    """A user with their organization's name, or None. Background jobs act as this user."""
    row = db.execute(
        select(User, Organization.name)
        .join(Organization, Organization.id == User.org_id)
        .where(User.id == user_id)
    ).first()
    if row is None:
        return None
    user, org_name = row
    return SessionUser(
        id=user.id,
        org_id=user.org_id,
        org_name=org_name,
        name=user.name,
        email=user.email,
        role=user.role,
    )


CurrentUser = Annotated[SessionUser, Depends(get_current_user)]


def _parse_uuid(value: object) -> uuid.UUID | None:
    if not isinstance(value, str):
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None
