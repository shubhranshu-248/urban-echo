"""Give the synthetic demo issues a believable, labelled history (strategy doc U18).

Seeded reports alone leave every demo issue "submitted", which hides most of the
product: moderation, partner work, the 72-hour challenge window, verified fixes, the
watch period and fixes that failed. This pass walks each untouched synthetic issue
along the real state-machine edges with backdated, clearly labelled events.

Every event says it is simulated, every actor is a suspended demo account, and the
whole pass is idempotent: issues that already have a status history are left alone.
"""

import random
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from urban_echo.circles import service as circles
from urban_echo.core import demo
from urban_echo.core.security import hash_password
from urban_echo.identity.models import Role, User, UserStatus
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus
from urban_echo.lifecycle import state_machine as sm
from urban_echo.lifecycle.models import Outcome, Resolution
from urban_echo.taxonomy.models import Category

LABEL = " (simulated for the demo; synthetic data)"
PARTNER_EMAIL = "ward-office@demo.urban-echo.invalid"
CHALLENGE = timedelta(hours=72)

# How far each issue gets, as cumulative probabilities. Young issues stop earlier
# anyway, because no step may land in the future.
STAGES = (
    (0.22, "submitted"),
    (0.42, "confirm"),
    (0.50, "acknowledge"),
    (0.55, "assign"),
    (0.62, "start_work"),
    (0.68, "submit_resolution"),
    (1.00, "verify"),
)
ORDER = ["confirm", "acknowledge", "assign", "start_work", "submit_resolution", "verify"]
GAP_DAYS = {
    "confirm": (0.2, 2.0),
    "acknowledge": (0.5, 3.0),
    "assign": (0.5, 2.0),
    "start_work": (1.0, 5.0),
    "submit_resolution": (1.0, 7.0),
}
ROLE = {
    "confirm": "moderator",
    "acknowledge": "partner",
    "assign": "partner",
    "start_work": "resolver",
    "submit_resolution": "partner",
    "verify": "moderator",
    "reject_resolution": "moderator",
    "start_watch": "system",
    "close": "system",
    "reopen": "system",
}
REASONS = {
    "submit_resolution": "Repair completed by the ward office",
    "reject_resolution": "Residents reported it is still there during the challenge window",
    "reopen": "A resident reported it is back during the watch period",
}
DEFAULT_REASON = "Demo step"
DISPUTE_RATE = 0.12
REOPEN_RATE = 0.15


def _partner(db: Session) -> User:
    user = db.scalar(select(User).where(User.email == PARTNER_EMAIL))
    if user is None:
        user = User(
            email=PARTNER_EMAIL,
            display_name="Demo ward office (synthetic)",
            password_hash=hash_password(PARTNER_EMAIL + "-no-login"),
            role=Role.PARTNER,
            status=UserStatus.SUSPENDED,
        )
        db.add(user)
        db.flush()
    return user


def _step(
    db: Session, issue: Issue, action: str, when: datetime, by: str = "lifecycle", **data: Any
) -> None:
    t = sm.BY_NAME[action]
    if issue.status not in t.sources:
        raise ValueError(f"{issue.ref}: cannot {action} from {issue.status.value}")
    reason = REASONS.get(action, DEFAULT_REASON)
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_role=ROLE[action],
            type="status.changed",
            from_status=issue.status.value,
            to_status=t.target.value,
            reason=(reason + LABEL) if reason else None,
            data={"action": action, "simulated": by, **data},
            created_at=when,
        )
    )
    issue.status = t.target


def fix(db: Session, issue: Issue, when: datetime) -> None:
    """A simulated, verified and closed repair, e.g. before a problem recurs."""
    partner = _partner(db)
    submitted = when - CHALLENGE - timedelta(hours=2)
    if issue.status in sm.BY_NAME["confirm"].sources:
        confirmed = max(submitted - timedelta(days=2), issue.created_at)
        _step(db, issue, "confirm", confirmed, by="recurrence")
    _step(db, issue, "submit_resolution", submitted, by="recurrence")
    res = Resolution(
        issue_id=issue.id,
        submitted_by=partner.id,
        note="Repair completed" + LABEL,
        challenge_until=submitted + CHALLENGE,
        outcome=Outcome.VERIFIED.value,
        decided_at=when,
        decision_reason="Before and after photos match" + LABEL,
    )
    res.created_at = submitted
    db.add(res)
    db.flush()
    _step(db, issue, "verify", when, by="recurrence", resolution_id=res.id)
    _step(db, issue, "start_watch", when, by="recurrence")
    _step(db, issue, "close", when, by="recurrence", reason="watch_period_passed")
    issue.resolved_at = when


def label_existing(db: Session) -> int:
    """Older simulated steps had no reason line; give every one a visible label."""
    result = db.execute(
        update(IssueEvent)
        .where(IssueEvent.data["simulated"].astext.is_not(None), IssueEvent.reason.is_(None))
        .values(reason=DEFAULT_REASON + LABEL)
    )
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


def simulate(db: Session, rng: random.Random, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    already = db.scalar(
        select(IssueEvent.id).where(IssueEvent.data["simulated"].astext == "lifecycle").limit(1)
    )
    if already is not None:
        return 0  # the history was simulated once; later deploys must not advance it
    touched = exists().where(IssueEvent.issue_id == Issue.id, IssueEvent.type == "status.changed")
    todo = list(
        db.scalars(
            select(Issue)
            .where(Issue.synthetic.is_(True), Issue.status == IssueStatus.SUBMITTED, ~touched)
            .order_by(Issue.id)
        )
    )
    if not todo:
        return 0
    partner = _partner(db)
    watch_days = {c.id: c.watch_days for c in db.scalars(select(Category))}
    latest = now - timedelta(hours=1)
    last_change: dict[int, datetime] = {}
    for issue in todo:
        u = rng.random()
        target = next(stage for cut, stage in STAGES if u < cut)
        if target == "submitted":
            continue
        when = issue.created_at
        pending: Resolution | None = None
        for action in ORDER[: ORDER.index(target) + 1]:
            if action == "verify":
                when = when + CHALLENGE + timedelta(hours=rng.uniform(1, 30))
            else:
                when = when + timedelta(days=rng.uniform(*GAP_DAYS[action]))
            if when > latest:
                break
            if action == "submit_resolution":
                _step(db, issue, action, when)
                pending = Resolution(
                    issue_id=issue.id,
                    submitted_by=partner.id,
                    note="Repair completed" + LABEL,
                    challenge_until=when + CHALLENGE,
                )
                pending.created_at = when
                db.add(pending)
                db.flush()
                continue
            if action == "verify" and pending is not None:
                res = pending
                res.decided_at = when
                if rng.random() < DISPUTE_RATE:
                    res.outcome = Outcome.DISPUTED.value
                    res.decision_reason = REASONS["reject_resolution"] + LABEL
                    _step(db, issue, "reject_resolution", when, outcome="disputed")
                    break
                res.outcome = Outcome.VERIFIED.value
                res.decision_reason = "Before and after photos match" + LABEL
                _step(db, issue, "verify", when, resolution_id=res.id)
                issue.resolved_at = when
                days = watch_days.get(issue.category_id, 30)
                issue.watch_until = when + timedelta(days=days)
                _step(db, issue, "start_watch", when + timedelta(minutes=1), days=days)
                if rng.random() < REOPEN_RATE:
                    back = when + timedelta(days=rng.uniform(3, days * 0.8))
                    if back <= latest:
                        _step(db, issue, "reopen", back)
                        issue.resolved_at = None
                        issue.watch_until = None
                        break
                if issue.watch_until <= latest:
                    _step(db, issue, "close", issue.watch_until, reason="watch_period_passed")
                break
            _step(db, issue, action, when)
        last_change[issue.id] = max(
            (e.created_at for e in db.new if isinstance(e, IssueEvent) and e.issue_id == issue.id),
            default=issue.updated_at,
        )
    db.flush()
    for issue in todo:
        issues.refresh(db, issue)
        # refresh stamps "now"; keep the simulated history's own last-change time.
        issue.updated_at = last_change.get(issue.id, issue.updated_at)
    db.commit()
    return len(todo)


def assign_crew(db: Session) -> int:
    """Give demo field work to the demo crews, so the crew view has jobs. Idempotent."""
    accounts = demo.ensure_all(db)
    crews = [accounts["resolver"].id, accounts["resolver"].id, accounts["resolver_b"].id]
    todo = db.scalars(
        select(Issue)
        .where(
            Issue.synthetic.is_(True),
            Issue.assignee_id.is_(None),
            Issue.status.in_([IssueStatus.ASSIGNED, IssueStatus.IN_PROGRESS]),
        )
        .order_by(Issue.id)
    ).all()
    for n, issue in enumerate(todo):
        issue.assignee_id = crews[n % len(crews)]
    circles.ensure_demo(db)
    db.commit()
    return len(todo)
