"""Event payloads, HMAC signatures and the (simulated) delivery log."""

import hashlib
import hmac
import json
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from urban_echo.issues.models import Issue, Visibility
from urban_echo.taxonomy.models import Category
from urban_echo.webhooks.models import WebhookDelivery, WebhookEndpoint

EVENTS = ("issue.created", "issue.status_changed", "resolution.submitted", "issue.reopened")
MAX_ENDPOINTS = 3
KEEP_DELIVERIES = 50


class WebhookError(ValueError):
    """Safe to show."""


def sign(secret: str, timestamp: int, body: str) -> str:
    """Stripe-style: t=<unix>,v1=<hex HMAC-SHA256 of "<t>.<body>">."""
    mac = hmac.new(secret.encode(), f"{timestamp}.{body}".encode(), hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={mac}"


def create(db: Session, owner_id: uuid.UUID, url: str, events: list[str]) -> WebhookEndpoint:
    if not url.startswith("https://"):
        raise WebhookError("Use an https:// address.")
    bad = sorted(set(events) - set(EVENTS))
    if bad or not events:
        raise WebhookError("Choose at least one known event.")
    count = db.scalar(select(func.count()).where(WebhookEndpoint.owner_id == owner_id)) or 0
    if count >= MAX_ENDPOINTS:
        raise WebhookError(f"You can register up to {MAX_ENDPOINTS} endpoints.")
    ep = WebhookEndpoint(
        owner_id=owner_id,
        url=url,
        events=sorted(set(events)),
        secret="whsec_" + secrets.token_hex(24),
    )
    db.add(ep)
    db.flush()
    return ep


def _issue_payload(db: Session, issue: Issue) -> dict[str, Any]:
    slug = db.scalar(select(Category.slug).where(Category.id == issue.category_id))
    lat, lng = db.execute(
        select(
            func.ST_Y(select(Issue.public_point).where(Issue.id == issue.id).scalar_subquery()),
            func.ST_X(select(Issue.public_point).where(Issue.id == issue.id).scalar_subquery()),
        )
    ).one()
    return {
        "id": issue.id,
        "ref": issue.ref,
        "category": slug,
        "status": issue.status.value,
        "priority": issue.priority,
        "location": {"lat": round(lat, 5), "lng": round(lng, 5)},
        "synthetic": issue.synthetic,
    }


def deliver(db: Session, ep: WebhookEndpoint, event: str, data: dict[str, Any]) -> WebhookDelivery:
    now = datetime.now(UTC)
    payload = {
        "id": f"evt_{secrets.token_hex(8)}",
        "type": event,
        "created_at": now.isoformat(),
        "data": data,
    }
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    d = WebhookDelivery(
        endpoint_id=ep.id,
        event=event,
        payload=payload,
        signature=sign(ep.secret, int(now.timestamp()), body),
    )
    db.add(d)
    db.flush()
    # Keep the log short.
    keep = (
        select(WebhookDelivery.id)
        .where(WebhookDelivery.endpoint_id == ep.id)
        .order_by(WebhookDelivery.created_at.desc(), WebhookDelivery.id.desc())
        .limit(KEEP_DELIVERIES)
    )
    db.execute(
        delete(WebhookDelivery).where(
            WebhookDelivery.endpoint_id == ep.id, WebhookDelivery.id.not_in(keep)
        )
    )
    return d


def emit(db: Session, issue: Issue, event: str, extra: dict[str, Any] | None = None) -> int:
    """Record a delivery for every active endpoint subscribed to `event`. Public issues only."""
    if issue.visibility != Visibility.PUBLIC:
        return 0
    endpoints = db.scalars(
        select(WebhookEndpoint).where(
            WebhookEndpoint.active.is_(True), WebhookEndpoint.events.contains([event])
        )
    ).all()
    if not endpoints:
        return 0
    data = {"issue": _issue_payload(db, issue), **(extra or {})}
    for ep in endpoints:
        deliver(db, ep, event, data)
    return len(endpoints)


def on_status_change(db: Session, issue: Issue, action: str, before: str | None) -> None:
    extra = {"action": action, "from": before, "to": issue.status.value}
    emit(db, issue, "issue.status_changed", extra)
    if action == "submit_resolution":
        emit(db, issue, "resolution.submitted", extra)
    if action == "reopen":
        emit(db, issue, "issue.reopened", extra)
