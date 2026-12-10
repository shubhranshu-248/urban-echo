"""Following issues, watch zones and the inbox (U13)."""

import pytest

from tests.factories import HERE, report_body, seed
from tests.test_lifecycle import act, new_issue, resident, staff
from urban_echo.identity.models import Role


@pytest.fixture
def cats(db):
    return seed(db)


def inbox(client):
    return client.get("/api/v1/me/inbox").json()


def test_reporters_follow_and_hear_about_status_changes(db, cats):
    asha = resident("asha@example.org")
    issue = new_issue(asha, cats["road-damage"].id)["issue_id"]
    detail = asha.get(f"/api/v1/issues/{issue}").json()
    assert detail["following"] is True and detail["followers"] == 1

    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    assert act(mod, issue, "confirm").status_code == 200
    box = inbox(asha)
    assert box["unread"] == 1 and box["items"][0]["kind"] == "confirmed"
    assert inbox(mod)["unread"] == 0  # the actor is never notified

    assert asha.post("/api/v1/me/inbox/read", json={}).json() == 1
    assert asha.get("/api/v1/me/inbox/unread").json() == 0


def test_followers_hear_new_observations_but_not_their_own(db, cats):
    asha = resident("asha@example.org")
    issue = new_issue(asha, cats["road-damage"].id)["issue_id"]
    bina = resident("bina@example.org")
    assert bina.put(f"/api/v1/issues/{issue}/follow").json() == {"following": True, "followers": 2}
    body = report_body(cats["road-damage"].id, issue_id=issue, observation_type="got_worse")
    assert bina.post("/api/v1/reports", json=body).status_code == 201
    assert [n["kind"] for n in inbox(asha)["items"]] == ["new_observation"]
    assert inbox(bina)["unread"] == 0
    # Repeats refresh one unread notification instead of piling up.
    chandra = resident("chandra@example.org")
    body = report_body(cats["road-damage"].id, issue_id=issue, observation_type="still_present")
    chandra.post("/api/v1/reports", json=body)
    assert inbox(asha)["unread"] == 1
    assert bina.delete(f"/api/v1/issues/{issue}/follow").json()["following"] is False


def test_watch_zone_alerts_for_new_public_issues_nearby(db, cats):
    asha = resident("asha@example.org")
    zone = {"name": "Home", **HERE, "radius_m": 300, "category_ids": [cats["streetlight"].id]}
    created = asha.post("/api/v1/me/zones", json=zone)
    assert created.status_code == 201 and created.json()["open_issues"] == 0

    bina = resident("bina@example.org")
    new_issue(bina, cats["road-damage"].id)  # other category: no alert
    new_issue(bina, cats["streetlight"].id, description="Streetlight off for a week near gate.")
    box = inbox(asha)
    assert [n["kind"] for n in box["items"]] == ["new_in_zone"]
    assert box["items"][0]["data"]["zone"] == "Home"
    # Held (possible personal data) issues never alert neighbours.
    held = report_body(cats["streetlight"].id, description="Light out, call 98765 43210")
    bina.post("/api/v1/reports", json=held)
    assert inbox(asha)["unread"] == 1
    assert asha.get("/api/v1/me/zones").json()[0]["open_issues"] >= 1


def test_zone_limits_and_privacy(db, cats):
    asha = resident("asha@example.org")
    bad = {"name": "x", **HERE, "radius_m": 50}
    assert asha.post("/api/v1/me/zones", json=bad).status_code == 422
    ids = [
        asha.post("/api/v1/me/zones", json={"name": f"P{i}", **HERE, "radius_m": 200}).json()["id"]
        for i in range(5)
    ]
    sixth = asha.post("/api/v1/me/zones", json={"name": "P6", **HERE, "radius_m": 200})
    assert sixth.status_code == 422
    bina = resident("bina@example.org")
    assert bina.get("/api/v1/me/zones").json() == []
    assert bina.delete(f"/api/v1/me/zones/{ids[0]}").status_code == 404
    assert asha.delete(f"/api/v1/me/zones/{ids[0]}").status_code == 204


def test_cannot_follow_hidden_issue(db, cats):
    asha = resident("asha@example.org")
    held = report_body(cats["waste"].id, description="Garbage dumped, call me on 98765 43210")
    issue = asha.post("/api/v1/reports", json=held).json()["issue_id"]
    bina = resident("bina@example.org")
    assert bina.put(f"/api/v1/issues/{issue}/follow").status_code == 404
