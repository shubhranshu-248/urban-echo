"""Who hears about what. Fan-out happens in the same transaction as the change.

Rules: never notify the person who caused the change; only notify about issues the
recipient may see; zone alerts only for public issues; one unread notification per
issue and kind is enough (repeats refresh it instead of piling up).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, delete, false, func, or_, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from urban_echo.core.geo import make_point, within_m
from urban_echo.engage.models import Follow, Notification, WatchZone
from urban_echo.issues.models import Issue, Visibility
from urban_echo.reports.models import Report

MAX_ZONES = 5
MIN_RADIUS_M, MAX_RADIUS_M = 100, 2000

# State-machine action -> what a follower is told. Missing = not worth a notification.
ACTION_KINDS = {
    "confirm": "confirmed",
    "acknowledge": "acknowledged",
    "assign": "assigned",
    "start_work": "in_progress",
    "submit_resolution": "fix_submitted",
    "verify": "fix_verified",
    "reject_resolution": "fix_disputed",
    "reopen": "reopened",
    "close": "closed",
}


class EngageError(ValueError):
    """Safe to show."""


def follow(db: Session, user_id: uuid.UUID, issue_id: int) -> None:
    db.execute(
        insert(Follow)
        .values(user_id=user_id, issue_id=issue_id)
        .on_conflict_do_nothing(constraint="uq_follows_user_issue")
    )


def unfollow(db: Session, user_id: uuid.UUID, issue_id: int) -> None:
    db.execute(delete(Follow).where(Follow.user_id == user_id, Follow.issue_id == issue_id))


def is_following(db: Session, user_id: uuid.UUID | None, issue_id: int) -> bool:
    if user_id is None:
        return False
    return (
        db.scalar(select(Follow.id).where(Follow.user_id == user_id, Follow.issue_id == issue_id))
        is not None
    )


def follow_state(db: Session, user_id: uuid.UUID | None, issue_id: int) -> tuple[bool, int]:
    """Whether this viewer follows the issue, and how many people do, in one query."""
    mine = Follow.user_id == user_id if user_id else false()
    row = db.execute(
        select(func.coalesce(func.bool_or(mine), false()), func.count()).where(
            Follow.issue_id == issue_id
        )
    ).one()
    return bool(row[0]), int(row[1])


def follower_count(db: Session, issue_id: int) -> int:
    return db.scalar(select(func.count()).where(Follow.issue_id == issue_id)) or 0


def _may_see(issue: Issue) -> Any:
    """SQL: the recipient (Follow.user_id) may see this issue."""
    if issue.visibility == Visibility.PUBLIC:
        return true()
    return (
        select(Report.id)
        .where(Report.issue_id == issue.id, Report.reporter_id == Follow.user_id)
        .exists()
    )


def notify_followers(
    db: Session, issue: Issue, kind: str, actor_id: uuid.UUID | None, data: dict[str, Any]
) -> list[uuid.UUID]:
    recipients = list(
        db.scalars(
            select(Follow.user_id).where(
                Follow.issue_id == issue.id,
                Follow.user_id != actor_id if actor_id else true(),
                _may_see(issue),
            )
        )
    )
    _deliver(db, recipients, issue.id, kind, data)
    return recipients


def notify_zones(db: Session, issue: Issue, actor_id: uuid.UUID | None) -> int:
    if issue.visibility != Visibility.PUBLIC or issue.synthetic:
        return 0
    point = select(Issue.public_point).where(Issue.id == issue.id).scalar_subquery()
    rows = db.execute(
        select(WatchZone.user_id, WatchZone.name).where(
            within_m(WatchZone.center, point, WatchZone.radius_m),  # type: ignore[arg-type]
            or_(
                func.jsonb_array_length(WatchZone.category_ids) == 0,
                WatchZone.category_ids.contains([issue.category_id]),
            ),
            WatchZone.user_id != actor_id if actor_id else true(),
        )
    ).all()
    seen: dict[uuid.UUID, str] = {}
    for user_id, name in rows:
        seen.setdefault(user_id, name)
    for user_id, name in seen.items():
        _deliver(db, [user_id], issue.id, "new_in_zone", {"zone": name})
    from urban_echo.circles import service as circles  # noqa: PLC0415 (import cycle)

    # One alert per person: someone watching the place already heard about it.
    circles.notify(db, issue, "new_in_circle", actor_id, skip=set(seen))
    return len(seen)


def _deliver(
    db: Session, users: list[uuid.UUID], issue_id: int, kind: str, data: dict[str, Any]
) -> int:
    for user_id in users:
        existing = db.scalar(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.issue_id == issue_id,
                Notification.kind == kind,
                Notification.read_at.is_(None),
            )
        )
        if existing is not None:
            existing.created_at = datetime.now(UTC)
            existing.data = {**data, "repeats": int(existing.data.get("repeats", 1)) + 1}
        else:
            db.add(Notification(user_id=user_id, issue_id=issue_id, kind=kind, data=data))
    return len(users)


def on_status_change(
    db: Session, issue: Issue, action: str, actor_id: uuid.UUID | None, reason: str | None
) -> None:
    kind = ACTION_KINDS.get(action)
    if kind is None:
        return
    told = notify_followers(db, issue, kind, actor_id, {"reason": reason} if reason else {})
    if action == "submit_resolution":
        # Circles around it are asked to go and look: residents' checks drive verification.
        from urban_echo.circles import service as circles  # noqa: PLC0415 (import cycle)

        circles.notify(db, issue, "fix_to_check", actor_id, skip=set(told))


def add_zone(
    db: Session,
    user_id: uuid.UUID,
    name: str,
    lat: float,
    lng: float,
    radius_m: int,
    category_ids: list[int],
) -> WatchZone:
    count = db.scalar(select(func.count()).where(WatchZone.user_id == user_id)) or 0
    if count >= MAX_ZONES:
        raise EngageError(f"You can keep up to {MAX_ZONES} places.")
    if not MIN_RADIUS_M <= radius_m <= MAX_RADIUS_M:
        raise EngageError(f"Radius must be {MIN_RADIUS_M} to {MAX_RADIUS_M} metres.")
    zone = WatchZone(
        user_id=user_id,
        name=name.strip()[:60] or "My place",
        center=make_point(lat, lng),
        radius_m=radius_m,
        category_ids=sorted(set(category_ids)),
    )
    db.add(zone)
    db.flush()
    return zone


def unread_count(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count()).where(
                Notification.user_id == user_id, Notification.read_at.is_(None)
            )
        )
        or 0
    )


def mark_read(db: Session, user_id: uuid.UUID, ids: list[int] | None) -> int:
    cond = and_(Notification.user_id == user_id, Notification.read_at.is_(None))
    if ids is not None:
        cond = and_(cond, Notification.id.in_(ids))
    result = db.execute(update(Notification).where(cond).values(read_at=datetime.now(UTC)))
    return int(getattr(result, "rowcount", 0) or 0)
