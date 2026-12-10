"""Community circles: members only, invite codes, fix-check walks and alerts."""

import pytest

from tests.factories import HERE, seed
from tests.test_lifecycle import act, new_issue, resident, staff
from urban_echo.identity.models import Role


@pytest.fixture
def cats(db):
    return seed(db)


def make_circle(client, **over):
    body = {"name": "Gandhi Ward RWA", "description": "", **HERE, "radius_m": 600, **over}
    r = client.post("/api/v1/circles", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_circles_are_private_and_joined_by_code(db, cats):
    asha = resident("asha@example.org")
    circle = make_circle(asha)
    assert circle["role"] == "organiser" and circle["members"] == 1
    bina = resident("bina@example.org")
    assert bina.get(f"/api/v1/circles/{circle['id']}").status_code == 404
    assert bina.post("/api/v1/circles/join", json={"code": "WRONGCODE"}).status_code == 422
    joined = bina.post("/api/v1/circles/join", json={"code": circle["invite_code"].lower()})
    assert joined.status_code == 200 and joined.json()["members"] == 2
    assert [c["role"] for c in bina.get("/api/v1/circles").json()["items"]] == ["member"]

    # Only the organiser rotates the code; the old one stops working.
    assert bina.post(f"/api/v1/circles/{circle['id']}/invite-code").status_code == 403
    new = asha.post(f"/api/v1/circles/{circle['id']}/invite-code").json()["invite_code"]
    assert new != circle["invite_code"]
    chandra = resident("chandra@example.org")
    assert (
        chandra.post("/api/v1/circles/join", json={"code": circle["invite_code"]}).status_code
        == 422
    )

    # The organiser leaving hands the circle to the longest-standing member.
    assert asha.delete(f"/api/v1/circles/{circle['id']}/membership").status_code == 204
    assert bina.get(f"/api/v1/circles/{circle['id']}").json()["role"] == "organiser"


def test_outside_service_area_is_refused(db, cats):
    asha = resident("asha@example.org")
    r = asha.post(
        "/api/v1/circles",
        json={"name": "Far away", "lat": 19.07, "lng": 72.87, "radius_m": 500},
    )
    assert r.status_code == 422


def test_fix_check_walk_and_alerts(db, cats):
    asha = resident("asha@example.org")
    circle = make_circle(asha)
    bina = resident("bina@example.org")
    bina.post("/api/v1/circles/join", json={"code": circle["invite_code"]})

    chandra = resident("chandra@example.org")
    issue = new_issue(chandra, cats["road-damage"].id)["issue_id"]
    kinds = [n["kind"] for n in bina.get("/api/v1/me/inbox").json()["items"]]
    assert kinds == ["new_in_circle"]

    chandra.post("/api/v1/circles/join", json={"code": circle["invite_code"]})
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    act(mod, issue, "confirm")
    r = partner.post(
        f"/api/v1/issues/{issue}/resolutions",
        json={"note": "Pothole filled and levelled.", "evidence_ids": []},
    )
    assert r.status_code == 201, r.text

    detail = bina.get(f"/api/v1/circles/{circle['id']}").json()
    assert [s["issue_id"] for s in detail["walk"]] == [issue]
    assert detail["walk"][0]["challenge_open"] is True
    box = bina.get("/api/v1/me/inbox").json()["items"]
    assert "fix_to_check" in [n["kind"] for n in box]
    # The reporter is in the circle but follows the issue: one alert, not two.
    chandra_kinds = [n["kind"] for n in chandra.get("/api/v1/me/inbox").json()["items"]]
    assert "fix_submitted" in chandra_kinds and "fix_to_check" not in chandra_kinds
