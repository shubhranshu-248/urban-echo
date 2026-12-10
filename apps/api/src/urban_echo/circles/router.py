from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from urban_echo.circles import service
from urban_echo.circles.schemas import CircleDetail, CircleIn, CircleList, CircleRow, JoinIn
from urban_echo.core import ratelimit
from urban_echo.core.db import get_db
from urban_echo.identity.deps import current_user
from urban_echo.identity.models import User

router = APIRouter(tags=["circles"])


def _fail(e: Exception) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))


def _detail(db: Session, user: User, circle_id: int) -> CircleDetail:
    d = service.detail(db, user, circle_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Circle not found.")
    return CircleDetail.model_validate(d)


@router.get("/circles", response_model=CircleList)
def circles(db: Session = Depends(get_db), user: User = Depends(current_user)) -> CircleList:
    return CircleList(
        items=[CircleRow.model_validate(c) for c in service.list_mine(db, user)],
        demo=service.demo_invite(db),
    )


@router.post("/circles", response_model=CircleDetail, status_code=201)
def create(
    body: CircleIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> CircleDetail:
    try:
        c = service.create(db, user, body.name, body.description, body.lat, body.lng, body.radius_m)
    except service.CircleError as e:
        db.rollback()
        raise _fail(e) from None
    db.commit()
    return _detail(db, user, c.id)


@router.post("/circles/join", response_model=CircleDetail)
def join(
    body: JoinIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> CircleDetail:
    # Codes are short; slow down guessing.
    ratelimit.enforce(db, "circle-join", str(user.id), 20, 3600)
    try:
        c = service.join(db, user, body.code)
    except service.CircleError as e:
        db.rollback()
        raise _fail(e) from None
    db.commit()
    return _detail(db, user, c.id)


@router.get("/circles/{circle_id}", response_model=CircleDetail)
def detail(
    circle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> CircleDetail:
    """Members only: anyone else gets 'not found', so circles can't be discovered."""
    return _detail(db, user, circle_id)


@router.delete("/circles/{circle_id}/membership", status_code=204)
def leave(
    circle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> None:
    service.leave(db, user, circle_id)
    db.commit()


@router.post("/circles/{circle_id}/invite-code", response_model=CircleDetail)
def rotate(
    circle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> CircleDetail:
    try:
        service.rotate_code(db, user, circle_id)
    except service.CircleError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(e)) from None
    db.commit()
    return _detail(db, user, circle_id)
