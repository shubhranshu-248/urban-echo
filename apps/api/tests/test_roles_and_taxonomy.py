from sqlalchemy import select

from tests.conftest import make_client, register
from urban_echo.core.audit import AuditEvent

CATEGORY = {
    "slug": "streetlight",
    "name": "Broken streetlight",
    "match_radius_m": 15,
    "hazard_flags": [{"key": "dark_stretch", "label": "Dark stretch", "weight": 25}],
}


def test_resident_cannot_create_category(client):
    register(client)
    assert client.post("/api/v1/categories", json=CATEGORY).status_code == 403


def test_anonymous_cannot_create_category(client):
    assert client.post("/api/v1/categories", json=CATEGORY).status_code == 401


def test_admin_creates_and_updates_category_with_audit(admin_client, db):
    r = admin_client.post("/api/v1/categories", json=CATEGORY)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    upd = {**CATEGORY, "match_radius_m": 20, "reason": "Poles are 20 m apart here"}
    r = admin_client.put(f"/api/v1/categories/{cid}", json=upd)
    assert r.status_code == 200
    assert r.json()["match_radius_m"] == 20
    actions = list(db.scalars(select(AuditEvent.action).order_by(AuditEvent.id)))
    assert actions == ["category.created", "category.updated"]


def test_category_update_requires_reason(admin_client):
    cid = admin_client.post("/api/v1/categories", json=CATEGORY).json()["id"]
    r = admin_client.put(f"/api/v1/categories/{cid}", json=CATEGORY)
    assert r.status_code == 422


def test_public_list_hides_inactive(admin_client):
    admin_client.post("/api/v1/categories", json=CATEGORY)
    admin_client.post("/api/v1/categories", json={**CATEGORY, "slug": "old", "is_active": False})
    slugs = [c["slug"] for c in make_client().get("/api/v1/categories").json()]
    assert slugs == ["streetlight"]


def test_invalid_slug_rejected(admin_client):
    r = admin_client.post("/api/v1/categories", json={**CATEGORY, "slug": "Bad Slug"})
    assert r.status_code == 422


def test_admin_changes_role_with_audit_and_cannot_change_own(admin_client, db):
    other = make_client()
    user = register(other, "mod@example.org", "Mod")
    r = admin_client.put(
        f"/api/v1/admin/users/{user['id']}/role",
        json={"role": "moderator", "reason": "Volunteer moderator for the pilot"},
    )
    assert r.status_code == 200 and r.json()["role"] == "moderator"
    assert other.get("/api/v1/me").json()["role"] == "moderator"
    me = admin_client.get("/api/v1/me").json()
    r = admin_client.put(
        f"/api/v1/admin/users/{me['id']}/role", json={"role": "resident", "reason": "test"}
    )
    assert r.status_code == 400
    ev = db.scalar(select(AuditEvent).where(AuditEvent.action == "user.role_changed"))
    assert ev is not None and ev.data == {"from": "resident", "to": "moderator"}


def test_moderator_cannot_change_roles(client, admin_client):
    target = register(make_client(), "t@example.org", "Target")
    mod = register(client, "m@example.org", "Mod")
    admin_client.put(
        f"/api/v1/admin/users/{mod['id']}/role", json={"role": "moderator", "reason": "pilot"}
    )
    assert client.get("/api/v1/me").json()["role"] == "moderator"
    r = client.put(
        f"/api/v1/admin/users/{target['id']}/role", json={"role": "admin", "reason": "escalate"}
    )
    assert r.status_code == 403
