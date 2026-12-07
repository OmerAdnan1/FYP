"""Session routes. The dev login (pick a seeded user, no password) exists only when
DEV_LOGIN=true; it is for local development and the demo, never for real users."""

import uuid

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select

from app.auth.models import Organization, User
from app.auth.session import SESSION_USER_KEY, CurrentUser
from app.db import DbSession

router = APIRouter(prefix="/auth", tags=["auth"])
dev_router = APIRouter(prefix="/auth", tags=["auth"])


class UserOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str
    name: str
    email: str
    role: str


class DevLoginIn(BaseModel):
    user_id: uuid.UUID


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut(**user.__dict__)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request) -> None:
    request.session.clear()


@dev_router.get("/dev-users", response_model=list[UserOut])
def dev_users(db: DbSession) -> list[UserOut]:
    rows = db.execute(
        select(User, Organization.name)
        .join(Organization, Organization.id == User.org_id)
        .order_by(Organization.name, User.role, User.name)
    ).all()
    return [_user_out(user, org_name) for user, org_name in rows]


@dev_router.post("/dev-login", response_model=UserOut)
def dev_login(body: DevLoginIn, request: Request, db: DbSession) -> UserOut:
    row = db.execute(
        select(User, Organization.name)
        .join(Organization, Organization.id == User.org_id)
        .where(User.id == body.user_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    user, org_name = row
    request.session.clear()
    request.session[SESSION_USER_KEY] = str(user.id)
    return _user_out(user, org_name)


def _user_out(user: User, org_name: str) -> UserOut:
    return UserOut(
        id=user.id,
        org_id=user.org_id,
        org_name=org_name,
        name=user.name,
        email=user.email,
        role=user.role,
    )
