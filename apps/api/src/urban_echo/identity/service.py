"""Account and session rules, independent of HTTP."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from urban_echo.core import audit
from urban_echo.core.config import get_settings
from urban_echo.core.security import hash_password, hash_token, new_session_token, verify_password
from urban_echo.identity.models import Role, User, UserSession, UserStatus

# Verifying against a dummy hash keeps login time similar for unknown emails,
# so response timing does not reveal which emails have accounts.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-password")


class EmailTakenError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


def normalise_email(email: str) -> str:
    return email.strip().lower()


def register(db: Session, email: str, display_name: str, password: str) -> User:
    email = normalise_email(email)
    if db.scalar(select(User.id).where(User.email == email)):
        raise EmailTakenError
    user = User(email=email, display_name=display_name, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == normalise_email(email)))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise InvalidCredentialsError
    if not verify_password(password, user.password_hash) or user.status != UserStatus.ACTIVE:
        raise InvalidCredentialsError
    return user


def start_session(db: Session, user: User) -> str:
    """Create a session and return the raw token (only its hash is stored)."""
    token = new_session_token()
    expires = datetime.now(UTC) + timedelta(days=get_settings().session_days)
    db.add(UserSession(user_id=user.id, token_hash=hash_token(token), expires_at=expires))
    db.commit()
    return token


def user_for_token(db: Session, token: str) -> User | None:
    now = datetime.now(UTC)
    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > now)
    ).first()
    if row is None:
        return None
    session, user = row
    if user.status != UserStatus.ACTIVE:
        return None
    # Touch at most once an hour to avoid a write on every request.
    if now - session.last_seen_at > timedelta(hours=1):
        session.last_seen_at = now
        db.commit()
    return user


def end_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    db.commit()


def set_role(
    db: Session, *, actor_id: uuid.UUID, user_id: uuid.UUID, role: Role, reason: str
) -> User | None:
    user = db.get(User, user_id)
    if user is None:
        return None
    previous = user.role
    user.role = role
    audit.record(
        db,
        actor_id=actor_id,
        action="user.role_changed",
        target_type="user",
        target_id=str(user.id),
        reason=reason,
        data={"from": previous.value, "to": role.value},
    )
    db.commit()
    return user
