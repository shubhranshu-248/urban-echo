from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from urban_echo.core.audit import AuditEvent
from urban_echo.core.db import get_db
from urban_echo.identity.deps import require_roles
from urban_echo.identity.models import Role, User
from urban_echo.webhooks import service
from urban_echo.webhooks.models import WebhookDelivery, WebhookEndpoint
from urban_echo.webhooks.schemas import (
    AuditRow,
    DeliveryOut,
    EndpointIn,
    EndpointOut,
    PlatformInfo,
)

router = APIRouter(tags=["platform"])
integrators = require_roles(Role.PARTNER)


def _out(db: Session, ep: WebhookEndpoint) -> EndpointOut:
    n = db.scalar(select(func.count()).where(WebhookDelivery.endpoint_id == ep.id)) or 0
    return EndpointOut(
        id=ep.id,
        url=ep.url,
        events=ep.events,
        secret=ep.secret,
        active=ep.active,
        created_at=ep.created_at,
        deliveries=n,
    )


def _mine(db: Session, user: User, endpoint_id: int) -> WebhookEndpoint:
    ep = db.get(WebhookEndpoint, endpoint_id)
    if ep is None or ep.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Endpoint not found.")
    return ep


@router.get("/platform/info", response_model=PlatformInfo)
def info() -> PlatformInfo:
    return PlatformInfo(events=list(service.EVENTS), max_endpoints=service.MAX_ENDPOINTS)


@router.get("/webhooks", response_model=list[EndpointOut])
def endpoints(
    db: Session = Depends(get_db), user: User = Depends(integrators)
) -> list[EndpointOut]:
    eps = db.scalars(
        select(WebhookEndpoint)
        .where(WebhookEndpoint.owner_id == user.id)
        .order_by(WebhookEndpoint.id)
    ).all()
    return [_out(db, ep) for ep in eps]


@router.post("/webhooks", response_model=EndpointOut, status_code=201)
def create(
    body: EndpointIn, db: Session = Depends(get_db), user: User = Depends(integrators)
) -> EndpointOut:
    """Register an endpoint. Deliveries are recorded and signed, never sent (simulated)."""
    try:
        ep = service.create(db, user.id, body.url.strip(), body.events)
    except service.WebhookError as e:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e)) from None
    db.commit()
    return _out(db, ep)


@router.delete("/webhooks/{endpoint_id}", status_code=204)
def remove(
    endpoint_id: int, db: Session = Depends(get_db), user: User = Depends(integrators)
) -> None:
    db.delete(_mine(db, user, endpoint_id))
    db.commit()


@router.post("/webhooks/{endpoint_id}/test", response_model=DeliveryOut, status_code=201)
def test(
    endpoint_id: int, db: Session = Depends(get_db), user: User = Depends(integrators)
) -> DeliveryOut:
    d = service.deliver(
        db, _mine(db, user, endpoint_id), "ping", {"message": "Hello from Urban Echo"}
    )
    db.commit()
    return DeliveryOut.model_validate(d, from_attributes=True)


@router.get("/webhooks/{endpoint_id}/deliveries", response_model=list[DeliveryOut])
def deliveries(
    endpoint_id: int, db: Session = Depends(get_db), user: User = Depends(integrators)
) -> list[DeliveryOut]:
    ep = _mine(db, user, endpoint_id)
    rows = db.scalars(
        select(WebhookDelivery)
        .where(WebhookDelivery.endpoint_id == ep.id)
        .order_by(WebhookDelivery.created_at.desc(), WebhookDelivery.id.desc())
        .limit(service.KEEP_DELIVERIES)
    ).all()
    return [DeliveryOut.model_validate(r, from_attributes=True) for r in rows]


@router.get("/admin/audit", response_model=list[AuditRow])
def audit_log(
    action: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.MODERATOR)),
) -> list[AuditRow]:
    """Append-only log of privileged actions (roles, moderation, appeals). Read-only."""
    q = (
        select(AuditEvent, User.display_name, User.role)
        .outerjoin(User, User.id == AuditEvent.actor_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    if action:
        q = q.where(AuditEvent.action.startswith(action))
    return [
        AuditRow(
            id=a.id,
            created_at=a.created_at,
            actor=name,
            actor_role=role.value if role else None,
            action=a.action,
            target_type=a.target_type,
            target_id=a.target_id,
            reason=a.reason,
            data=a.data,
        )
        for a, name, role in db.execute(q).all()
    ]
