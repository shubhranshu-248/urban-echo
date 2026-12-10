from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from urban_echo.connect import service
from urban_echo.core import audit
from urban_echo.core.db import get_db
from urban_echo.identity.deps import require_roles
from urban_echo.identity.models import Role, User
from urban_echo.issues import service as issues
from urban_echo.issues.models import Issue

router = APIRouter(tags=["connect"])


class LinkIn(BaseModel):
    to_issue_id: int
    type: Literal["duplicate", "related"]
    reason: str = Field(min_length=3, max_length=500)


class LinkOut(BaseModel):
    id: int
    from_issue_id: int
    to_issue_id: int
    type: str


@router.post(
    "/issues/{issue_id}/links", response_model=LinkOut, status_code=status.HTTP_201_CREATED
)
def link_issues(
    issue_id: int,
    body: LinkIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.MODERATOR)),
) -> LinkOut:
    """Moderators link issues without merging anything (report 28.2).

    Recurrence links are created by the system when a fixed problem comes back.
    """
    try:
        link = service.create_link(db, actor, issue_id, body.to_issue_id, body.type, body.reason)
        db.flush()
    except LookupError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.") from None
    except service.LinkError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e)) from None
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Link already exists.") from None
    for i in (issue_id, body.to_issue_id):
        issue = db.get(Issue, i)
        if issue is not None:
            issues.refresh(db, issue)
    audit.record(
        db,
        actor_id=actor.id,
        action=f"issue.link.{body.type}",
        target_type="issue",
        target_id=str(issue_id),
        reason=body.reason,
        data={"to": body.to_issue_id},
    )
    db.commit()
    return LinkOut(
        id=link.id, from_issue_id=link.from_issue_id, to_issue_id=link.to_issue_id, type=link.type
    )
