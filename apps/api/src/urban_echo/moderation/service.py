"""Moderation queue, decisions with a reason taxonomy, and appeals (upgrade U16 B)."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, case, or_, select
from sqlalchemy.orm import Session

from urban_echo.identity.models import User
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus, Visibility
from urban_echo.lifecycle import state_machine as sm
from urban_echo.lifecycle.models import IssueNote
from urban_echo.reports.models import Evidence, ModerationState, Report

# Codes, not free text, so decisions can be counted and audited. Labels live in the UI.
REJECT_REASONS = (
    "duplicate",
    "not_a_civic_issue",
    "offensive",
    "personal_information",
    "spam",
    "outside_service_area",
    "not_enough_detail",
)
HOLD_REASONS = ("personal_information", "needs_verification")


class ModerationError(ValueError):
    pass


def queue(db: Session, kind: str = "all", limit: int = 100) -> list[dict[str, Any]]:
    """Reports needing a decision, highest-priority issue first, then oldest first."""
    needs = or_(
        Report.moderation_state.in_([ModerationState.UNREVIEWED, ModerationState.HELD]),
        and_(
            Report.moderation_state == ModerationState.REJECTED,
            Report.appealed_at.is_not(None),
            Report.appeal_outcome.is_(None),
        ),
    )
    query = select(Report, Issue).join(Issue, Issue.id == Report.issue_id).where(needs)
    if kind == "held":
        query = query.where(Report.moderation_state == ModerationState.HELD)
    elif kind == "appeals":
        query = query.where(Report.appealed_at.is_not(None), Report.appeal_outcome.is_(None))
    held_first = case((Report.moderation_state == ModerationState.HELD, 0), else_=1)
    rows = db.execute(
        query.order_by(held_first, Issue.priority.desc(), Report.created_at).limit(limit)
    ).all()
    photos: dict[int, list[Evidence]] = {}
    for e in db.scalars(select(Evidence).where(Evidence.report_id.in_([r.id for r, _ in rows]))):
        if e.report_id is not None:
            photos.setdefault(e.report_id, []).append(e)
    return [
        {
            "report_id": r.id,
            "issue_id": i.id,
            "issue_ref": i.ref,
            "issue_title": i.title,
            "issue_status": i.status.value,
            "priority": i.priority,
            "observation_type": r.observation_type.value,
            "description": r.description,
            "moderation_state": r.moderation_state.value,
            "pii_flags": r.pii_flags,
            "synthetic": r.synthetic,
            "appeal_reason": r.appeal_reason if r.appeal_outcome is None else None,
            "created_at": r.created_at,
            "photos": [issues.evidence_out(e) for e in photos.get(r.id, [])],
        }
        for r, i in rows
    ]


def _event(db: Session, issue_id: int, actor: User, type_: str, **data: Any) -> None:
    reason = data.pop("reason", None)
    db.add(
        IssueEvent(
            issue_id=issue_id,
            actor_id=actor.id,
            actor_role=actor.role.value,
            type=type_,
            reason=reason,
            data=data,
        )
    )


def _sync_issue_visibility(db: Session, issue: Issue) -> None:
    """An issue is public once any of its reports is public; limited otherwise."""
    public = db.scalar(
        select(Report.id)
        .where(
            Report.issue_id == issue.id,
            Report.visibility == Visibility.PUBLIC,
            Report.moderation_state.in_([ModerationState.UNREVIEWED, ModerationState.APPROVED]),
        )
        .limit(1)
    )
    if issue.visibility != Visibility.HIDDEN:
        issue.visibility = Visibility.PUBLIC if public else Visibility.LIMITED


def moderate_report(
    db: Session, report: Report, actor: User, action: str, reason: str | None, note: str | None
) -> None:
    if report.reporter_id == actor.id:
        raise ModerationError("You cannot moderate your own report.")
    issue = db.get(Issue, report.issue_id)
    if issue is None:
        raise LookupError("Report without issue")
    if action == "approve":
        report.moderation_state = ModerationState.APPROVED
        report.visibility = Visibility.PUBLIC
    elif action == "hold":
        if reason not in HOLD_REASONS:
            raise ModerationError("Choose why the report is held.")
        report.moderation_state = ModerationState.HELD
        report.visibility = Visibility.LIMITED
    elif action == "reject":
        if reason not in REJECT_REASONS:
            raise ModerationError("Choose why the report is rejected.")
        report.moderation_state = ModerationState.REJECTED
        report.visibility = Visibility.LIMITED
    else:
        raise ModerationError("Unknown action.")
    report.moderated_by = actor.id
    report.moderated_at = datetime.now(UTC)
    report.moderation_reason = reason
    report.moderation_note = (note or "").strip() or None
    past = {"approve": "approved", "hold": "held", "reject": "rejected"}[action]
    _event(db, issue.id, actor, f"report.{past}", report_id=report.id, code=reason)
    _sync_issue_visibility(db, issue)
    # If every report of a still-unreviewed issue was rejected, the issue goes too.
    if action == "reject" and issue.status in (IssueStatus.SUBMITTED, IssueStatus.UNDER_REVIEW):
        remaining = db.scalar(
            select(Report.id)
            .where(Report.issue_id == issue.id, Report.moderation_state != ModerationState.REJECTED)
            .limit(1)
        )
        if remaining is None:
            sm.apply(db, issue, "reject", actor, f"All reports rejected ({reason}).")
    issues.refresh(db, issue)


def appeal(db: Session, report: Report, user: User, reason: str) -> None:
    if report.reporter_id != user.id:
        raise LookupError("Not your report")
    if report.moderation_state != ModerationState.REJECTED:
        raise ModerationError("Only rejected reports can be appealed.")
    if report.appealed_at is not None:
        raise ModerationError("This report has already been appealed.")
    report.appeal_reason = reason.strip()
    report.appealed_at = datetime.now(UTC)
    _event(db, report.issue_id, user, "report.appealed", report_id=report.id)


def decide_appeal(db: Session, report: Report, actor: User, overturn: bool, note: str) -> None:
    if report.appealed_at is None or report.appeal_outcome is not None:
        raise ModerationError("There is no open appeal on this report.")
    if report.moderated_by == actor.id:
        raise ModerationError("A different moderator must decide the appeal.")
    report.appeal_outcome = "overturned" if overturn else "upheld"
    _event(db, report.issue_id, actor, "report.appeal_decided", report_id=report.id,
           outcome=report.appeal_outcome, reason=note)  # fmt: skip
    if overturn:
        report.moderation_state = ModerationState.APPROVED
        report.visibility = Visibility.PUBLIC
        issue = db.get(Issue, report.issue_id)
        if issue is not None:
            if issue.status == IssueStatus.REJECTED:
                sm.apply(db, issue, "restore", actor, f"Appeal overturned: {note}")
            _sync_issue_visibility(db, issue)
            issues.refresh(db, issue)


def moderate_note(db: Session, note: IssueNote, actor: User, action: str) -> None:
    if action not in ("approve", "reject"):
        raise ModerationError("Unknown action.")
    note.moderation_state = "approved" if action == "approve" else "rejected"
    _event(db, note.issue_id, actor, f"note.{note.moderation_state}", note_id=note.id)


def held_notes(db: Session) -> list[IssueNote]:
    return list(
        db.scalars(
            select(IssueNote)
            .where(IssueNote.moderation_state == "held")
            .order_by(IssueNote.created_at)
        )
    )
