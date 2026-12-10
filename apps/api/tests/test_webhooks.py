"""Simulated webhooks are signed and recorded, never sent; the audit log is read-only."""

import hashlib
import hmac
import json

import pytest

from tests.factories import seed
from tests.test_lifecycle import act, new_issue, resident, staff
from urban_echo.identity.models import Role


@pytest.fixture
def cats(db):
    return seed(db)


def test_status_changes_become_signed_deliveries(db, cats):
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    bad = partner.post(
        "/api/v1/webhooks", json={"url": "http://x.example", "events": ["issue.created"]}
    )
    assert bad.status_code == 422
    ep = partner.post(
        "/api/v1/webhooks",
        json={
            "url": "https://ward.example/hooks",
            "events": ["issue.status_changed", "issue.created"],
        },
    ).json()
    assert ep["secret"].startswith("whsec_")

    asha = resident("asha@example.org")
    issue = new_issue(asha, cats["waste"].id)["issue_id"]
    act(mod, issue, "confirm")
    rows = partner.get(f"/api/v1/webhooks/{ep['id']}/deliveries").json()
    assert [r["event"] for r in rows] == ["issue.status_changed", "issue.created"]
    latest = rows[0]
    assert latest["status"] == "simulated"
    assert latest["payload"]["data"]["to"] == "confirmed"
    # No people in payloads.
    assert "asha" not in json.dumps(latest["payload"]).lower()
    # The signature verifies with the endpoint secret.
    t, v1 = (p.split("=", 1)[1] for p in latest["signature"].split(","))
    body = json.dumps(latest["payload"], separators=(",", ":"), sort_keys=True)
    expected = hmac.new(ep["secret"].encode(), f"{t}.{body}".encode(), hashlib.sha256).hexdigest()
    assert hmac.compare_digest(v1, expected)

    # Endpoints are private to their owner; residents can't register any.
    other, _ = staff(db, Role.PARTNER, "other@example.org")
    assert other.get(f"/api/v1/webhooks/{ep['id']}/deliveries").status_code == 404
    assert asha.get("/api/v1/webhooks").status_code == 403
    assert partner.post(f"/api/v1/webhooks/{ep['id']}/test").json()["event"] == "ping"


def test_audit_log_is_for_staff(db, cats, admin_client):
    asha = resident("asha@example.org")
    assert asha.get("/api/v1/admin/audit").status_code == 403
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    assert mod.get("/api/v1/admin/audit").status_code == 200
