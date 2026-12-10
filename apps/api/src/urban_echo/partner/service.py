"""Partner portal: the work board with service-level timers, crew assignment and bulk steps.

Service targets are simulated (category.ack_hours / fix_days); a real deployment would
take them from the municipality's citizen charter. Clocks are read from the issue
timeline, so they are explainable: "confirmed 30 h ago, target 24 h".

- Acknowledge stage: starts when the issue was last confirmed (a reopen restarts it).
- Fix stage: starts when the partner last acknowledged it. A rejected fix claim sends
  the issue back to work without restarting the clock, because the fix is still due.
- While a fix claim waits for verification the partner clock is paused.
"""

import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from urban_echo.core import demo
from urban_echo.identity.models import Role, User, UserStatus
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus
from urban_echo.lifecycle import service as lifecycle
from urban_echo.taxonomy.models import Category

S = IssueStatus
BOARD_STATUSES = (
    S.CONFIRMED,
    S.ACKNOWLEDGED,
    S.ASSIGNED,
    S.IN_PROGRESS,
    S.RESOLUTION_SUBMITTED,
)
FIX_STAGE = {S.ACKNOWLEDGED, S.ASSIGNED, S.IN_PROGRESS}
BULK_ACTIONS = ("acknowledge", "assign", "start_work")
DUE_SOON_SHARE = 0.25  # under a quarter of the window left


class PartnerError(ValueError):
    """Safe to show."""


@dataclass
class Sla:
    stage: str  # acknowledge | fix | verify
    started_at: datetime
    due_at: datetime | None
    state: str  # on_track | due_soon | breached | paused
    target_hours: int


def sla_for(
    status: S,
    confirmed_at: datetime,
    acked_at: datetime | None,
    ack_hours: int,
    fix_days: int,
    now: datetime,
) -> Sla:
    if status == S.RESOLUTION_SUBMITTED:
        return Sla("verify", acked_at or confirmed_at, None, "paused", fix_days * 24)
    if status in FIX_STAGE:
        start, hours, stage = acked_at or confirmed_at, fix_days * 24, "fix"
    else:
        start, hours, stage = confirmed_at, ack_hours, "acknowledge"
    due = start + timedelta(hours=hours)
    left = (due - now).total_seconds()
    if left < 0:
        state = "breached"
    elif left < hours * 3600 * DUE_SOON_SHARE:
        state = "due_soon"
    else:
        state = "on_track"
    return Sla(stage, start, due, state, hours)


def _stage_times(db: Session, ids: list[int]) -> dict[int, tuple[datetime | None, datetime | None]]:
    if not ids:
        return {}
    rows = db.execute(
        select(
            IssueEvent.issue_id,
            func.max(IssueEvent.created_at).filter(IssueEvent.to_status == S.CONFIRMED.value),
            func.max(IssueEvent.created_at).filter(IssueEvent.to_status == S.ACKNOWLEDGED.value),
        )
        .where(IssueEvent.issue_id.in_(ids), IssueEvent.type == "status.changed")
        .group_by(IssueEvent.issue_id)
    ).all()
    return {r[0]: (r[1], r[2]) for r in rows}


def board(db: Session, viewer: User, mine: bool = False) -> dict[str, Any]:
    q = (
        issues._summary_query()  # noqa: SLF001 (shared query shape)
        .add_columns(
            Category.ack_hours, Category.fix_days, User.display_name.label("assignee_name")
        )
        .outerjoin(User, User.id == Issue.assignee_id)
        .where(Issue.status.in_(BOARD_STATUSES))
        .order_by(Issue.priority.desc(), Issue.id)
        .limit(500)
    )
    if mine:
        q = q.where(Issue.assignee_id == viewer.id)
    rows = db.execute(q).all()
    times = _stage_times(db, [r[0].id for r in rows])
    now = datetime.now(UTC)
    items = []
    for r in rows:
        issue: Issue = r[0]
        confirmed_at, acked_at = times.get(issue.id, (None, None))
        sla = sla_for(
            issue.status,
            confirmed_at or issue.created_at,
            acked_at,
            r.ack_hours,
            r.fix_days,
            now,
        )
        items.append(
            {
                "issue": issues._summary(r),  # noqa: SLF001
                "assignee": (
                    {"id": issue.assignee_id, "name": r.assignee_name}
                    if issue.assignee_id
                    else None
                ),
                "sla": asdict(sla),
            }
        )
    counts = {k: 0 for k in ("on_track", "due_soon", "breached", "paused")}
    for it in items:
        counts[it["sla"]["state"]] += 1
    return {"items": items, "counts": counts, "performance": performance(db, now)}


def performance(db: Session, now: datetime, days: int = 30) -> dict[str, Any]:
    """How the partner did on steps taken in the last `days`, measured against targets."""
    since = now - timedelta(days=days)
    acted = (
        select(IssueEvent.issue_id)
        .where(
            IssueEvent.type == "status.changed",
            IssueEvent.created_at >= since,
            IssueEvent.to_status.in_([S.ACKNOWLEDGED.value, S.RESOLUTION_SUBMITTED.value]),
        )
        .distinct()
    )
    rows = db.execute(
        select(
            IssueEvent.issue_id,
            IssueEvent.to_status,
            IssueEvent.created_at,
            Category.ack_hours,
            Category.fix_days,
        )
        .join(Issue, Issue.id == IssueEvent.issue_id)
        .join(Category, Category.id == Issue.category_id)
        .where(
            IssueEvent.type == "status.changed",
            IssueEvent.issue_id.in_(acted),
            IssueEvent.to_status.in_(
                [S.CONFIRMED.value, S.ACKNOWLEDGED.value, S.RESOLUTION_SUBMITTED.value]
            ),
        )
        .order_by(IssueEvent.issue_id, IssueEvent.created_at)
    ).all()
    ack_hours: list[float] = []
    ack_ok = fix_ok = fixes = 0
    last: dict[int, dict[str, datetime]] = {}
    for issue_id, to, at, target_ack, target_fix in rows:
        seen = last.setdefault(issue_id, {})
        if to == S.CONFIRMED.value:
            seen.pop(S.ACKNOWLEDGED.value, None)
            seen[to] = at
            continue
        if to == S.ACKNOWLEDGED.value:
            seen[to] = at
            if at >= since and S.CONFIRMED.value in seen:
                h = (at - seen[S.CONFIRMED.value]).total_seconds() / 3600
                ack_hours.append(h)
                ack_ok += h <= target_ack
            continue
        start = seen.get(S.ACKNOWLEDGED.value) or seen.get(S.CONFIRMED.value)
        if at >= since and start is not None:
            fixes += 1
            fix_ok += (at - start) <= timedelta(days=target_fix)
    return {
        "days": days,
        "acknowledged": len(ack_hours),
        "acknowledged_on_time": ack_ok,
        "median_ack_hours": round(median(ack_hours), 1) if ack_hours else None,
        "fixes_submitted": fixes,
        "fixes_on_time": fix_ok,
    }


def crew(db: Session) -> list[dict[str, Any]]:
    open_jobs = (
        select(func.count())
        .where(
            Issue.assignee_id == User.id,
            Issue.status.in_([S.ASSIGNED, S.IN_PROGRESS]),
        )
        .scalar_subquery()
    )
    rows = db.execute(
        select(User.id, User.display_name, open_jobs.label("jobs"))
        .where(User.role == Role.RESOLVER, User.status == UserStatus.ACTIVE)
        .order_by(User.display_name)
    ).all()
    return [{"id": r.id, "name": r.display_name, "open_jobs": r.jobs} for r in rows]


def assign(db: Session, issue: Issue, actor: User, assignee_id: uuid.UUID | None) -> None:
    """Partner assigns a crew member. Without one, the office keeps the job itself."""
    if actor.role not in (Role.PARTNER, Role.ADMIN):
        raise PartnerError("Only the ward office assigns crews.")
    if assignee_id is not None:
        member = db.scalar(
            select(User).where(
                and_(
                    User.id == assignee_id,
                    User.role == Role.RESOLVER,
                    User.status == UserStatus.ACTIVE,
                )
            )
        )
        if member is None:
            raise PartnerError("Choose an active field crew member.")
    try:
        demo.check(actor, issue.synthetic)
    except demo.DemoRestrictedError as e:
        raise PartnerError(str(e)) from None
    if issue.status == S.ASSIGNED:
        # Re-assigning: no status change, but the timeline records it.
        issue.assignee_id = assignee_id
        db.add(
            IssueEvent(
                issue_id=issue.id,
                actor_id=actor.id,
                actor_role=actor.role.value,
                type="issue.reassigned",
                data={},
            )
        )
        return
    try:
        lifecycle.transition(db, issue, "assign", actor, None)
    except lifecycle.LifecycleError as e:
        raise PartnerError(str(e)) from None
    issue.assignee_id = assignee_id


def step(
    db: Session,
    issue: Issue,
    action: str,
    actor: User,
    reason: str | None = None,
    assignee_id: uuid.UUID | None = None,
) -> None:
    if action == "assign":
        return assign(db, issue, actor, assignee_id)
    try:
        lifecycle.transition(db, issue, action, actor, reason)
    except lifecycle.LifecycleError as e:
        raise PartnerError(str(e)) from None
    return None
