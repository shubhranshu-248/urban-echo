"""Partner portal: service-level timers, crew assignment, bulk steps, demo accounts."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from tests.conftest import make_client
from tests.factories import report_body, seed
from tests.test_lifecycle import act, new_issue, resident, staff
from urban_echo.identity.models import Role
from urban_echo.issues.models import Issue, IssueEvent
from urban_echo.issues.models import IssueStatus as S
from urban_echo.partner.service import sla_for


@pytest.fixture
def cats(db):
    return seed(db)


def confirmed_issue(db, cats, mod, reporter, slug="waste"):
    issue = new_issue(reporter, cats[slug].id)["issue_id"]
    assert act(mod, issue, "confirm").status_code == 200
    return issue


def test_sla_stages_and_states():
    now = datetime(2026, 12, 10, 12, tzinfo=UTC)
    t = sla_for(S.CONFIRMED, now - timedelta(hours=10), None, 24, 3, now)
    assert (t.stage, t.state, t.due_at) == ("acknowledge", "on_track", now + timedelta(hours=14))
    assert sla_for(S.CONFIRMED, now - timedelta(hours=20), None, 24, 3, now).state == "due_soon"
    assert sla_for(S.CONFIRMED, now - timedelta(hours=25), None, 24, 3, now).state == "breached"
    # The fix clock runs from acknowledgment, not from confirmation.
    fix = sla_for(S.IN_PROGRESS, now - timedelta(days=9), now - timedelta(days=1), 24, 3, now)
    assert (fix.stage, fix.state) == ("fix", "on_track")
    paused = sla_for(S.RESOLUTION_SUBMITTED, now, now, 24, 3, now)
    assert (paused.stage, paused.state, paused.due_at) == ("verify", "paused", None)


def test_board_shows_timers_from_the_timeline(db, cats):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    asha = resident("asha@example.org")
    late = confirmed_issue(db, cats, mod, asha)
    fresh = confirmed_issue(db, cats, mod, asha, "footpath-damage")
    # Pretend the first was confirmed two days ago (waste: acknowledge within 24 h).
    db.execute(
        update(IssueEvent)
        .where(IssueEvent.issue_id == late, IssueEvent.to_status == "confirmed")
        .values(created_at=datetime.now(UTC) - timedelta(days=2))
    )
    db.commit()

    board = partner.get("/api/v1/partner/board").json()
    by_id = {i["issue"]["id"]: i for i in board["items"]}
    assert by_id[late]["sla"]["state"] == "breached"
    assert by_id[late]["sla"]["target_hours"] == 24
    assert by_id[fresh]["sla"]["state"] == "on_track"
    assert board["counts"]["breached"] == 1 and board["simulated_targets"] is True
    # Residents never see the board.
    assert asha.get("/api/v1/partner/board").status_code == 403

    assert act(partner, late, "acknowledge").status_code == 200
    perf = partner.get("/api/v1/partner/board").json()["performance"]
    assert perf["acknowledged"] == 1 and perf["acknowledged_on_time"] == 0


def test_assign_to_crew_and_crew_sees_only_their_jobs(db, cats):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    crew, crew_user = staff(db, Role.RESOLVER, "crew@example.org")
    asha = resident("asha@example.org")
    a = confirmed_issue(db, cats, mod, asha)
    b = confirmed_issue(db, cats, mod, asha, "streetlight")
    for i in (a, b):
        assert act(partner, i, "acknowledge").status_code == 200

    assert [c["name"] for c in partner.get("/api/v1/partner/crew").json()] == ["Crew"]
    r = partner.post(f"/api/v1/issues/{a}/assign", json={"assignee_id": str(crew_user.id)})
    assert r.status_code == 200 and r.json()["status"] == "assigned"
    # Only active field crew can be assigned.
    bad = partner.post(f"/api/v1/issues/{b}/assign", json={"assignee_id": str(_.id)})
    assert bad.status_code == 409

    jobs = crew.get("/api/v1/partner/board?mine=true").json()["items"]
    assert [j["issue"]["id"] for j in jobs] == [a]
    assert jobs[0]["assignee"]["name"] == "Crew"
    # Starting unassigned work takes it.
    assert act(crew, b, "start_work").status_code == 200
    assert db.get(Issue, b).assignee_id == crew_user.id


def test_bulk_steps_apply_one_by_one(db, cats):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    asha = resident("asha@example.org")
    ids = [confirmed_issue(db, cats, mod, asha) for _ in range(3)]
    unconfirmed = new_issue(asha, cats["waste"].id)["issue_id"]
    r = partner.post(
        "/api/v1/partner/bulk",
        json={"issue_ids": [*ids, unconfirmed, 999999], "action": "acknowledge"},
    ).json()
    assert r["done"] == 3
    failed = {x["issue_id"]: x["error"] for x in r["results"] if not x["ok"]}
    assert set(failed) == {unconfirmed, 999999}
    assert {db.get(Issue, i).status for i in ids} == {S.ACKNOWLEDGED}
    assert db.get(Issue, unconfirmed).status == S.SUBMITTED


def test_demo_accounts_only_touch_demo_data(db, cats):
    asha = resident("asha@example.org")
    real = new_issue(asha, cats["waste"].id)["issue_id"]
    fake = new_issue(asha, cats["streetlight"].id)["issue_id"]
    db.execute(update(Issue).where(Issue.id == fake).values(synthetic=True))
    db.commit()

    demo = make_client()
    me = demo.post("/api/v1/auth/demo", json={"role": "moderator"})
    assert me.status_code == 200 and me.json()["is_demo"] is True
    assert me.json()["role"] == "moderator"
    assert act(demo, fake, "confirm").status_code == 200
    refused = act(demo, real, "confirm")
    assert refused.status_code == 409 and "demo data" in refused.json()["detail"]
    body = report_body(cats["waste"].id)
    assert demo.post("/api/v1/reports", json=body).status_code == 403
    # Admin is never offered, and demo roles can't be changed.
    assert demo.post("/api/v1/auth/demo", json={"role": "admin"}).status_code == 422


def test_crew_cannot_reassign_work(db, cats):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    crew, crew_user = staff(db, Role.RESOLVER, "crew@example.org")
    issue = confirmed_issue(db, cats, mod, resident("asha@example.org"))
    act(partner, issue, "acknowledge")
    partner.post(f"/api/v1/issues/{issue}/assign", json={"assignee_id": str(crew_user.id)})
    r = crew.post("/api/v1/partner/bulk", json={"issue_ids": [issue], "action": "assign"}).json()
    assert r["done"] == 0 and "ward office" in r["results"][0]["error"]
    assert db.get(Issue, issue).assignee_id == crew_user.id
