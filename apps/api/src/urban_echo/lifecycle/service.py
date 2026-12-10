"""Fix claims, verification with separation of duties, the watch period, and notes."""

import time
import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from urban_echo.core import demo, pii
from urban_echo.identity.models import Role, User
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus
from urban_echo.lifecycle import state_machine as sm
from urban_echo.lifecycle.models import NOTE_KINDS, IssueNote, Outcome, Resolution
from urban_echo.reports.models import (
    Evidence,
    EvidenceType,
    ModerationState,
    ObservationType,
    Report,
)
from urban_echo.taxonomy.models import Category

CHALLENGE_HOURS = 72
COMMUNITY_CONFIRMATIONS = 2  # residents saying "looks fixed" can end the window early


class LifecycleError(ValueError):
    """A rule refused the step; the message is safe to show."""


def _demo(actor: User, issue: Issue) -> None:
    try:
        demo.check(actor, issue.synthetic)
    except demo.DemoRestrictedError as e:
        raise LifecycleError(str(e)) from None


def _watch_days(db: Session, issue: Issue) -> int:
    return db.scalar(select(Category.watch_days).where(Category.id == issue.category_id)) or 0


def transition(db: Session, issue: Issue, action: str, actor: User, reason: str | None) -> None:
    t = sm.BY_NAME.get(action)
    if t is None or t.via != "manual":
        raise LifecycleError("This step has its own form.")
    try:
        sm.apply(db, issue, action, actor, reason)
    except sm.TransitionError as e:
        raise LifecycleError(str(e)) from None
    if action == "start_work" and issue.assignee_id is None and actor.role == Role.RESOLVER:
        issue.assignee_id = actor.id  # a crew member starting unassigned work takes it
    issues.refresh(db, issue)


def latest_resolution(db: Session, issue_id: int) -> Resolution | None:
    return db.scalar(
        select(Resolution)
        .where(Resolution.issue_id == issue_id)
        .order_by(Resolution.id.desc())
        .limit(1)
    )


def submit_resolution(
    db: Session, issue: Issue, actor: User, note: str, evidence_ids: list[uuid.UUID]
) -> Resolution:
    photos = []
    if evidence_ids:
        photos = list(
            db.scalars(
                select(Evidence).where(
                    Evidence.id.in_(evidence_ids),
                    Evidence.uploader_id == actor.id,
                    Evidence.report_id.is_(None),
                    Evidence.resolution_id.is_(None),
                )
            )
        )
        if len(photos) != len(set(evidence_ids)):
            raise LifecycleError("One of the photos could not be attached. Please upload it again.")
    try:
        sm.apply(db, issue, "submit_resolution", actor, note)
    except sm.TransitionError as e:
        raise LifecycleError(str(e)) from None
    res = Resolution(
        issue_id=issue.id,
        submitted_by=actor.id,
        note=note.strip(),
        challenge_until=datetime.now(UTC) + timedelta(hours=CHALLENGE_HOURS),
    )
    db.add(res)
    db.flush()
    for p in photos:
        p.resolution_id = res.id
        p.evidence_type = EvidenceType.RESOLUTION
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_id=actor.id,
            actor_role=actor.role.value,
            type="resolution.submitted",
            data={"resolution_id": res.id, "photos": len(photos), "hours": CHALLENGE_HOURS},
        )
    )
    issues.refresh(db, issue)
    return res


def confirmations(db: Session, res: Resolution) -> int:
    """Distinct residents (not the resolver) who said "looks fixed" after the claim."""
    return (
        db.scalar(
            select(func.count(func.distinct(Report.reporter_id))).where(
                Report.issue_id == res.issue_id,
                Report.observation_type == ObservationType.LOOKS_FIXED,
                Report.created_at >= res.created_at,
                Report.reporter_id != res.submitted_by,
                Report.moderation_state != ModerationState.REJECTED,
            )
        )
        or 0
    )


def decide(
    db: Session, issue: Issue, res: Resolution, actor: User, outcome: str, reason: str | None
) -> None:
    _demo(actor, issue)
    if res.outcome != Outcome.PENDING.value or issue.status != IssueStatus.RESOLUTION_SUBMITTED:
        raise LifecycleError("This fix claim has already been decided.")
    reason = (reason or "").strip() or None
    if outcome == Outcome.VERIFIED.value:
        if actor.id == res.submitted_by:
            raise LifecycleError("You cannot verify a fix you submitted yourself.")
        window_open = datetime.now(UTC) < res.challenge_until
        if window_open and confirmations(db, res) < COMMUNITY_CONFIRMATIONS:
            raise LifecycleError(
                "The public challenge window is still open. Verify after it closes, or once "
                f"{COMMUNITY_CONFIRMATIONS} residents confirm it looks fixed."
            )
        try:
            sm.apply(db, issue, "verify", actor, reason, {"resolution_id": res.id})
        except sm.TransitionError as e:
            raise LifecycleError(str(e)) from None
        days = _watch_days(db, issue)
        if days > 0:
            sm.apply(db, issue, "start_watch", None, data={"days": days}, watch_days=days)
        else:
            sm.apply(db, issue, "close", None)
    elif outcome in (Outcome.NEEDS_MORE_EVIDENCE.value, Outcome.PARTIALLY_RESOLVED.value):
        if not reason:
            raise LifecycleError("Please say what is missing so the resolver can act on it.")
        try:
            sm.apply(db, issue, "reject_resolution", actor, reason, {"outcome": outcome})
        except sm.TransitionError as e:
            raise LifecycleError(str(e)) from None
    else:
        raise LifecycleError("Unknown outcome.")
    res.outcome = outcome
    res.decided_by = actor.id
    res.decided_at = datetime.now(UTC)
    res.decision_reason = reason
    issues.refresh(db, issue)


def on_observation(db: Session, issue: Issue, report: Report) -> None:
    """Residents' typed observations drive verification (U3, U9)."""
    if report.observation_type not in (ObservationType.STILL_PRESENT, ObservationType.GOT_WORSE):
        return
    data = {"report_id": report.id}
    if issue.status == IssueStatus.RESOLUTION_SUBMITTED:
        res = latest_resolution(db, issue.id)
        reason = "A resident reported it is still there during the challenge window."
        if res is not None and res.outcome == Outcome.PENDING.value:
            res.outcome = Outcome.DISPUTED.value
            res.decided_at = datetime.now(UTC)
            res.decision_reason = reason
        sm.apply(db, issue, "reject_resolution", None, reason, {**data, "outcome": "disputed"})
    elif issue.status == IssueStatus.WATCHING:
        sm.apply(
            db,
            issue,
            "reopen",
            None,
            "A resident reported it is back during the watch period.",
            data,
        )


def sweep(db: Session) -> int:
    """Close issues whose watch period ended without the problem coming back."""
    due = list(
        db.scalars(
            select(Issue).where(
                Issue.status == IssueStatus.WATCHING, Issue.watch_until <= datetime.now(UTC)
            )
        )
    )
    for issue in due:
        sm.apply(db, issue, "close", None, data={"reason": "watch_period_passed"})
        issues.refresh(db, issue)
    db.commit()
    return len(due)


_last_sweep = 0.0


def maybe_sweep(db: Session, every_seconds: float = 300) -> None:
    """Serverless has no scheduler here, so reads trigger a cheap, throttled sweep."""
    global _last_sweep  # noqa: PLW0603
    now = time.monotonic()
    if now - _last_sweep >= every_seconds:
        _last_sweep = now
        sweep(db)


def add_note(
    db: Session, issue: Issue, user: User, kind: str, text: str | None, since: date | None
) -> IssueNote:
    _demo(user, issue)
    if kind not in NOTE_KINDS:
        raise LifecycleError("Unknown note type.")
    text = (text or "").strip() or None
    if kind == "other" and not text:
        raise LifecycleError("Please add a few words.")
    flags = pii.screen(text) if text else []
    note = IssueNote(
        issue_id=issue.id,
        author_id=user.id,
        kind=kind,
        text=text,
        since=since if kind == "here_since" else None,
        moderation_state="held" if flags else "unreviewed",
        pii_flags=flags,
    )
    db.add(note)
    db.flush()
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_id=user.id,
            actor_role=user.role.value,
            type="note.added",
            data={"note_id": note.id, "kind": kind, "held": bool(flags)},
        )
    )
    return note
