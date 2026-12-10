"""FastAPI dependencies for authentication and role checks."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from urban_echo.core.config import get_settings
from urban_echo.core.db import get_db
from urban_echo.identity import service
from urban_echo.identity.models import Role, User


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(get_settings().session_cookie_name)
    if not token:
        return None
    return service.user_for_token(db, token)


def viewer(request: Request, db: Session = Depends(get_db)) -> User | None:
    """The signed-in user, or None for `?public=1` reads (which the CDN may cache)."""
    if request.query_params.get("public") == "1":
        return None
    return optional_user(request, db)


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Please sign in.")
    return user


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Allow only the listed roles. Admins are always allowed."""
    allowed = set(roles) | {Role.ADMIN}

    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You do not have permission.")
        return user

    return checker
