import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from urban_echo.core import demo, ratelimit
from urban_echo.core.config import get_settings
from urban_echo.core.db import get_db
from urban_echo.identity import service
from urban_echo.identity.deps import current_user, require_roles
from urban_echo.identity.models import Role, User
from urban_echo.identity.schemas import LoginIn, MeOut, RegisterIn, RoleUpdateIn

router = APIRouter(tags=["identity"])


def _limit_auth(request: Request, db: Session) -> None:
    s = get_settings()
    ratelimit.enforce(
        db, "auth", ratelimit.client_key(request), s.auth_rate_limit, s.auth_rate_window_seconds
    )


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name,
        token,
        max_age=s.session_days * 86400,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/auth/register", response_model=MeOut, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> User:
    _limit_auth(request, db)
    try:
        user = service.register(db, body.email, body.display_name, body.password)
    except service.EmailTakenError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="An account with this email already exists."
        ) from None
    _set_cookie(response, service.start_session(db, user))
    return user


@router.post("/auth/login", response_model=MeOut)
def login(
    body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> User:
    _limit_auth(request, db)
    try:
        user = service.authenticate(db, body.email, body.password)
    except service.InvalidCredentialsError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect."
        ) from None
    _set_cookie(response, service.start_session(db, user))
    return user


class DemoIn(BaseModel):
    role: Literal["moderator", "partner", "resolver"]


@router.post("/auth/demo", response_model=MeOut)
def demo_login(
    body: DemoIn, request: Request, response: Response, db: Session = Depends(get_db)
) -> User:
    """Sign in to a shared demo account. It can only change synthetic demo data."""
    if not get_settings().demo_login:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Demo sign-in is turned off.")
    _limit_auth(request, db)
    user = demo.ensure(db, body.role)
    db.commit()
    _set_cookie(response, service.start_session(db, user))
    return user


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> None:
    s = get_settings()
    token = request.cookies.get(s.session_cookie_name)
    if token:
        service.end_session(db, token)
    response.delete_cookie(s.session_cookie_name, path="/")


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> User:
    return user


@router.put("/admin/users/{user_id}/role", response_model=MeOut)
def update_role(
    user_id: uuid.UUID,
    body: RoleUpdateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(Role.ADMIN)),
) -> User:
    if user_id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="You cannot change your own role.")
    target = db.get(User, user_id)
    if target is not None and target.is_demo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Demo accounts keep their role.")
    user = service.set_role(
        db, actor_id=admin.id, user_id=user_id, role=body.role, reason=body.reason
    )
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user
