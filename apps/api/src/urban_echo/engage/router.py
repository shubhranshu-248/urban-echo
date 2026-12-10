from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from urban_echo.core.db import get_db
from urban_echo.core.geo import within_m
from urban_echo.engage import service
from urban_echo.engage.models import Follow, Notification, WatchZone
from urban_echo.engage.schemas import (
    FollowingOut,
    FollowState,
    InboxOut,
    NotificationOut,
    ReadIn,
    ZoneIn,
    ZoneOut,
)
from urban_echo.identity.deps import current_user
from urban_echo.identity.models import User
from urban_echo.issues import service as issues
from urban_echo.issues.models import OPEN_STATUSES, Issue

router = APIRouter(tags=["engage"])


def _visible_issue(db: Session, user: User, issue_id: int) -> Issue:
    issue = db.scalar(select(Issue).where(Issue.id == issue_id, issues.visible_issues(user)))
    if issue is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return issue


@router.put("/issues/{issue_id}/follow", response_model=FollowState)
def follow(
    issue_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> FollowState:
    _visible_issue(db, user, issue_id)
    service.follow(db, user.id, issue_id)
    db.commit()
    return FollowState(following=True, followers=service.follower_count(db, issue_id))


@router.delete("/issues/{issue_id}/follow", response_model=FollowState)
def unfollow(
    issue_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> FollowState:
    service.unfollow(db, user.id, issue_id)
    db.commit()
    return FollowState(following=False, followers=service.follower_count(db, issue_id))


@router.get("/me/following", response_model=FollowingOut)
def following(db: Session = Depends(get_db), user: User = Depends(current_user)) -> FollowingOut:
    rows = db.execute(
        issues._summary_query()  # noqa: SLF001 (shared query shape)
        .join(Follow, Follow.issue_id == Issue.id)
        .where(Follow.user_id == user.id, issues.visible_issues(user))
        .order_by(Issue.updated_at.desc())
        .limit(200)
    ).all()
    return FollowingOut(items=[issues._summary(r) for r in rows])  # noqa: SLF001


def _zone_out(db: Session, z: WatchZone) -> ZoneOut:
    # The loaded attribute is raw WKB; read the stored geometry in SQL instead.
    center = select(WatchZone.center).where(WatchZone.id == z.id).scalar_subquery()
    lat, lng = db.execute(select(func.ST_Y(center), func.ST_X(center))).one()
    open_issues = (
        db.scalar(
            select(func.count()).where(
                issues.visible_issues(None),
                Issue.status.in_(list(OPEN_STATUSES)),
                within_m(Issue.public_point, center, z.radius_m),
            )
        )
        or 0
    )
    return ZoneOut(
        id=z.id,
        name=z.name,
        lat=round(lat, 6),
        lng=round(lng, 6),
        radius_m=z.radius_m,
        category_ids=z.category_ids,
        open_issues=open_issues,
    )


@router.get("/me/zones", response_model=list[ZoneOut])
def zones(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[ZoneOut]:
    found = db.scalars(select(WatchZone).where(WatchZone.user_id == user.id).order_by(WatchZone.id))
    return [_zone_out(db, z) for z in found]


@router.post("/me/zones", response_model=ZoneOut, status_code=status.HTTP_201_CREATED)
def add_zone(
    body: ZoneIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> ZoneOut:
    try:
        zone = service.add_zone(
            db, user.id, body.name, body.lat, body.lng, body.radius_m, body.category_ids
        )
    except service.EngageError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e)) from None
    db.commit()
    db.refresh(zone)
    return _zone_out(db, zone)


@router.delete("/me/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone(
    zone_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> Response:
    zone = db.get(WatchZone, zone_id)
    if zone is None or zone.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Place not found.")
    db.delete(zone)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/inbox", response_model=InboxOut)
def inbox(
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> InboxOut:
    q = (
        select(Notification, Issue.title)
        .join(Issue, Issue.id == Notification.issue_id)
        .where(Notification.user_id == user.id, issues.visible_issues(user))
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    )
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    items = [
        NotificationOut(
            id=n.id,
            kind=n.kind,
            issue_id=n.issue_id,
            ref=f"UE-{n.issue_id:05d}",
            title=title,
            data=n.data,
            created_at=n.created_at,
            read=n.read_at is not None,
        )
        for n, title in db.execute(q).all()
    ]
    return InboxOut(items=items, unread=service.unread_count(db, user.id))


@router.get("/me/inbox/unread", response_model=int)
def unread(db: Session = Depends(get_db), user: User = Depends(current_user)) -> int:
    return service.unread_count(db, user.id)


@router.post("/me/inbox/read", response_model=int)
def read(body: ReadIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> int:
    n = service.mark_read(db, user.id, body.ids)
    db.commit()
    return n
