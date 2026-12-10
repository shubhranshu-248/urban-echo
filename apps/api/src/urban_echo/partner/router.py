from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from urban_echo.core.db import get_db
from urban_echo.identity.deps import require_roles
from urban_echo.identity.models import Role, User
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue
from urban_echo.issues.schemas import IssueDetail
from urban_echo.partner import service
from urban_echo.partner.schemas import (
    AssignIn,
    BoardOut,
    BulkIn,
    BulkOut,
    BulkResult,
    CrewMember,
)

router = APIRouter(tags=["partner"])
field_staff = require_roles(Role.PARTNER, Role.RESOLVER)
partners = require_roles(Role.PARTNER)


@router.get("/partner/board", response_model=BoardOut)
def board(
    mine: bool = False, db: Session = Depends(get_db), user: User = Depends(field_staff)
) -> BoardOut:
    """Open work with service-level timers. `mine=true` is the field crew's job list."""
    return BoardOut.model_validate(service.board(db, user, mine=mine))


@router.get("/partner/crew", response_model=list[CrewMember])
def crew(db: Session = Depends(get_db), _: User = Depends(field_staff)) -> list[CrewMember]:
    return [CrewMember.model_validate(c) for c in service.crew(db)]


@router.post("/issues/{issue_id}/assign", response_model=IssueDetail)
def assign(
    issue_id: int, body: AssignIn, db: Session = Depends(get_db), user: User = Depends(partners)
) -> IssueDetail:
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    try:
        service.assign(db, issue, user, body.assignee_id)
    except service.PartnerError as e:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e)) from None
    issues.refresh(db, issue)
    db.commit()
    detail = issues.get_detail(db, user, issue_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return detail


@router.post("/partner/bulk", response_model=BulkOut)
def bulk(body: BulkIn, db: Session = Depends(get_db), user: User = Depends(field_staff)) -> BulkOut:
    """Apply one step to many issues. Each is checked and recorded on its own timeline;
    one refusal does not undo the others."""
    found = {i.id: i for i in db.scalars(select(Issue).where(Issue.id.in_(body.issue_ids)))}
    results = []
    for issue_id in dict.fromkeys(body.issue_ids):
        issue = found.get(issue_id)
        if issue is None:
            results.append(BulkResult(issue_id=issue_id, ok=False, error="Issue not found."))
            continue
        try:
            with db.begin_nested():
                service.step(db, issue, body.action, user, body.reason, body.assignee_id)
            results.append(BulkResult(issue_id=issue_id, ok=True))
        except service.PartnerError as e:
            results.append(BulkResult(issue_id=issue_id, ok=False, error=str(e)))
    db.commit()
    return BulkOut(done=sum(r.ok for r in results), results=results)
