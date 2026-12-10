from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from urban_echo.core import audit, perf
from urban_echo.core.db import get_db
from urban_echo.identity.deps import require_roles
from urban_echo.identity.models import Role, User
from urban_echo.taxonomy.models import Category
from urban_echo.taxonomy.schemas import CategoryIn, CategoryOut, CategoryUpdateIn

router = APIRouter(prefix="/categories", tags=["taxonomy"])


@router.get("", response_model=list[CategoryOut])
def list_categories(
    response: Response, include_inactive: bool = False, db: Session = Depends(get_db)
) -> list[Category]:
    perf.cache_public(response, perf.SHARED)
    q = select(Category).order_by(Category.sort_order, Category.name)
    if not include_inactive:
        q = q.where(Category.is_active.is_(True))
    return list(db.scalars(q))


def _check_parent(db: Session, parent_id: int | None, self_id: int | None = None) -> None:
    if parent_id is None:
        return
    if parent_id == self_id or db.get(Category, parent_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid parent category."
        )


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    body: CategoryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(Role.ADMIN)),
) -> Category:
    if db.scalar(select(Category.id).where(Category.slug == body.slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A category with this slug exists.")
    _check_parent(db, body.parent_id)
    data = body.model_dump()
    category = Category(**data)
    db.add(category)
    db.flush()
    audit.record(
        db,
        actor_id=admin.id,
        action="category.created",
        target_type="category",
        target_id=str(category.id),
        data={"slug": category.slug},
    )
    db.commit()
    return category


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    body: CategoryUpdateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(Role.ADMIN)),
) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Category not found.")
    clash = db.scalar(select(Category.id).where(Category.slug == body.slug))
    if clash is not None and clash != category_id:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A category with this slug exists.")
    _check_parent(db, body.parent_id, category_id)
    changes = {}
    for field, value in body.model_dump(exclude={"reason"}).items():
        if getattr(category, field) != value:
            changes[field] = {"from": getattr(category, field), "to": value}
            setattr(category, field, value)
    audit.record(
        db,
        actor_id=admin.id,
        action="category.updated",
        target_type="category",
        target_id=str(category.id),
        reason=body.reason,
        data=changes,
    )
    db.commit()
    return category
