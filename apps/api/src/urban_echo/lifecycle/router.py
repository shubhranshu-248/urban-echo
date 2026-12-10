import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from urban_echo.core import audit, demo
from urban_echo.core.db import get_db
from urban_echo.identity.deps import current_user, require_roles
from urban_echo.identity.models import Role, User
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue, IssueEvent
from urban_echo.issues.schemas import IssueDetail
from urban_echo.lifecycle import service
from urban_echo.lifecycle.schemas import DecisionIn, NoteIn, ResolutionIn, TransitionIn

router = APIRouter(tags=["lifecycle"])


def _issue(db: Session, user: User, issue_id: int) -> Issue:
    issue = db.scalar(select(Issue).where(Issue.id == issue_id).where(issues.visible_issues(user)))
    if issue is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return issue


def _detail(db: Session, user: User, issue_id: int) -> IssueDetail:
    d = issues.get_detail(db, user, issue_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return d


def _fail(e: Exception) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=str(e))


@router.post("/issues/{issue_id}/transitions", response_model=IssueDetail)
def transition(
    issue_id: int,
    body: TransitionIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> IssueDetail:
    """Move an issue along the lifecycle. The state machine checks role and reason."""
    issue = _issue(db, user, issue_id)
    try:
        service.transition(db, issue, body.action, user, body.reason)
    except service.LifecycleError as e:
        db.rollback()
        raise _fail(e) from None
    db.commit()
    return _detail(db, user, issue_id)


@router.post("/issues/{issue_id}/resolutions", response_model=IssueDetail, status_code=201)
def submit_resolution(
    issue_id: int,
    body: ResolutionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.PARTNER, Role.RESOLVER)),
) -> IssueDetail:
    issue = _issue(db, user, issue_id)
    try:
        ids = [uuid.UUID(x) for x in body.evidence_ids]
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bad photo id.") from None
    try:
        service.submit_resolution(db, issue, user, body.note, ids)
    except service.LifecycleError as e:
        db.rollback()
        raise _fail(e) from None
    db.commit()
    return _detail(db, user, issue_id)


@router.post("/issues/{issue_id}/resolutions/{resolution_id}/decision", response_model=IssueDetail)
def decide(
    issue_id: int,
    resolution_id: int,
    body: DecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.MODERATOR)),
) -> IssueDetail:
    issue = _issue(db, user, issue_id)
    res = service.latest_resolution(db, issue_id)
    if res is None or res.id != resolution_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fix claim not found.")
    try:
        service.decide(db, issue, res, user, body.outcome, body.reason)
    except service.LifecycleError as e:
        db.rollback()
        raise _fail(e) from None
    audit.record(
        db,
        actor_id=user.id,
        action=f"resolution.{body.outcome}",
        target_type="issue",
        target_id=str(issue_id),
        reason=body.reason,
        data={"resolution_id": res.id},
    )
    db.commit()
    return _detail(db, user, issue_id)


@router.post("/issues/{issue_id}/notes", response_model=IssueDetail, status_code=201)
def add_note(
    issue_id: int,
    body: NoteIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> IssueDetail:
    issue = _issue(db, user, issue_id)
    try:
        service.add_note(db, issue, user, body.kind, body.text, body.since)
    except service.LifecycleError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e)) from None
    db.commit()
    return _detail(db, user, issue_id)


class TitleIn(BaseModel):
    title: str = Field(min_length=5, max_length=140)
    reason: str = Field(min_length=3, max_length=300)


@router.patch("/issues/{issue_id}", response_model=IssueDetail)
def edit_title(
    issue_id: int,
    body: TitleIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.MODERATOR)),
) -> IssueDetail:
    """Auto titles are generic; moderators make them specific (e.g. name the landmark)."""
    issue = _issue(db, user, issue_id)
    try:
        demo.check(user, issue.synthetic)
    except demo.DemoRestrictedError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(e)) from None
    old = issue.title
    issue.title = body.title.strip()
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_id=user.id,
            actor_role=user.role.value,
            type="issue.retitled",
            reason=body.reason,
            data={"from": old, "to": issue.title},
        )
    )
    db.commit()
    return _detail(db, user, issue_id)


class SweepOut(BaseModel):
    closed: int


@router.post("/admin/sweep", response_model=SweepOut)
def sweep(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))) -> SweepOut:
    """Close issues whose watch period passed (also runs automatically on reads)."""
    return SweepOut(closed=service.sweep(db))
