"""Shared demo accounts: try Urban Echo as a moderator, ward office or field crew member.

Anyone can sign in to these without a password, so they are fenced in on the server:
they may only change synthetic demo data (issues and reports created by the scenario
tool), never real residents' reports, and they cannot file reports themselves. Personal
features (follows, watched places, inbox) work as for any account.
"""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from urban_echo.core.security import hash_password
from urban_echo.identity.models import Role, User, UserStatus

DOMAIN = "demo.urban-echo.invalid"
# key -> (email local part, display name, role, offered on the sign-in page)
ACCOUNTS: dict[str, tuple[str, str, Role, bool]] = {
    "moderator": ("demo-moderator", "Demo moderator", Role.MODERATOR, True),
    "partner": ("demo-ward-office", "Demo ward office", Role.PARTNER, True),
    "resolver": ("demo-crew-a", "Demo field crew A", Role.RESOLVER, True),
    "resolver_b": ("demo-crew-b", "Demo field crew B", Role.RESOLVER, False),
}
LOGIN_ROLES = tuple(k for k, v in ACCOUNTS.items() if v[3])
MESSAGE = (
    "Demo accounts can only change demo data. Create your own account to work on real reports."
)
NO_REPORTS = "Demo accounts can't file reports. Create a free account to report an issue."


class DemoRestrictedError(PermissionError):
    """Safe to show."""


def ensure(db: Session, key: str) -> User:
    local, name, role, _ = ACCOUNTS[key]
    email = f"{local}@{DOMAIN}"
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            display_name=name,
            # Unusable: nobody knows it, and demo sign-in never checks a password.
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role=role,
            status=UserStatus.ACTIVE,
            is_demo=True,
        )
        db.add(user)
        db.flush()
    # Never let a shared account drift into more power (or out of service).
    user.role, user.status, user.is_demo = role, UserStatus.ACTIVE, True
    return user


def ensure_all(db: Session) -> dict[str, User]:
    return {k: ensure(db, k) for k in ACCOUNTS}


def check(actor: User | None, synthetic: bool) -> None:
    if actor is not None and actor.is_demo and not synthetic:
        raise DemoRestrictedError(MESSAGE)


def check_can_report(actor: User) -> None:
    if actor.is_demo:
        raise DemoRestrictedError(NO_REPORTS)
