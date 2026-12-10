from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from urban_echo.core import audit, demo
from urban_echo.core.db import get_db
from urban_echo.identity.deps import current_user, require_roles
from urban_echo.identity.models import Role, User
from urban_echo.issues.models import Issue
from urban_echo.lifecycle.models import IssueNote
from urban_echo.moderation import service
from urban_echo.moderation.schemas import (
    AppealDecisionIn,
    AppealIn,
    HeldNote,
    ModerateIn,
    NoteModerateIn,
    QueueItem,
    QueueOut,
    UserRow,
)
from urban_echo.reports.models import Report

router = APIRouter(tags=["moderation"])
moderator = require_roles(Role.MODERATOR)


@router.get("/moderation/queue", response_model=QueueOut)
def get_queue(
    kind: str = Query("all", pattern="^(all|held|appeals)$"),
    db: Session = Depends(get_db),
    _: User = Depends(moderator),
) -> QueueOut:
    return QueueOut(
        reports=[QueueItem(**r) for r in service.queue(db, kind)],
        notes=[
            HeldNote(
                id=n.id,
                issue_id=n.issue_id,
                kind=n.kind,
                text=n.text,
                pii_flags=n.pii_flags,
                created_at=n.created_at,
            )
            for n in service.held_notes(db)
        ],
        reject_reasons=list(service.REJECT_REASONS),
        hold_reasons=list(service.HOLD_REASONS),
    )


def _demo(actor: User, synthetic: bool) -> None:
    try:
        demo.check(actor, synthetic)
    except demo.DemoRestrictedError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(e)) from None


def _report(db: Session, report_id: int) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


@router.post("/moderation/reports/{report_id}", status_code=204)
def moderate(
    report_id: int,
    body: ModerateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(moderator),
) -> None:
    report = _report(db, report_id)
    _demo(actor, report.synthetic)
    try:
        service.moderate_report(db, report, actor, body.action, body.reason, body.note)
    except service.ModerationError as e:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e)) from None
    audit.record(
        db,
        actor_id=actor.id,
        action=f"report.{body.action}",
        target_type="report",
        target_id=str(report_id),
        reason=body.reason,
    )
    db.commit()


@router.post("/reports/{report_id}/appeal", status_code=204)
def appeal(
    report_id: int,
    body: AppealIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> None:
    report = _report(db, report_id)
    try:
        service.appeal(db, report, user, body.reason)
    except LookupError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Report not found.") from None
    except service.ModerationError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e)) from None
    db.commit()


@router.post("/moderation/reports/{report_id}/appeal", status_code=204)
def decide_appeal(
    report_id: int,
    body: AppealDecisionIn,
    db: Session = Depends(get_db),
    actor: User = Depends(moderator),
) -> None:
    report = _report(db, report_id)
    _demo(actor, report.synthetic)
    try:
        service.decide_appeal(db, report, actor, body.overturn, body.note)
    except service.ModerationError as e:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e)) from None
    audit.record(
        db,
        actor_id=actor.id,
        action="report.appeal." + ("overturned" if body.overturn else "upheld"),
        target_type="report",
        target_id=str(report_id),
        reason=body.note,
    )
    db.commit()


@router.post("/moderation/notes/{note_id}", status_code=204)
def moderate_note(
    note_id: int,
    body: NoteModerateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(moderator),
) -> None:
    note = db.get(IssueNote, note_id)
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Note not found.")
    _demo(actor, bool(db.scalar(select(Issue.synthetic).where(Issue.id == note.issue_id))))
    service.moderate_note(db, note, actor, body.action)
    db.commit()


@router.get("/admin/users", response_model=list[UserRow])
def list_users(
    q: str | None = Query(None, max_length=80),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.ADMIN)),
) -> list[UserRow]:
    """Real accounts only; suspended synthetic demo residents are left out."""
    query = select(User).where(~User.email.like("%@demo.urban-echo.invalid"))
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(User.email.ilike(like) | User.display_name.ilike(like))
    return [
        UserRow(
            id=str(u.id),
            email=u.email,
            display_name=u.display_name,
            role=u.role.value,
            status=u.status.value,
            created_at=u.created_at,
        )
        for u in db.scalars(query.order_by(User.created_at.desc()).limit(200))
    ]
