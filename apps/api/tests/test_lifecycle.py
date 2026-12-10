"""Milestone 4: lifecycle state machine, verification, watch period, moderation, notes."""

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from tests.conftest import make_client, register
from tests.factories import HERE, TEN_M_EAST, jpeg_with_exif, report_body, seed
from urban_echo.identity.models import Role, User
from urban_echo.issues.models import Issue, IssueEvent
from urban_echo.issues.models import IssueStatus as S
from urban_echo.lifecycle import service as lifecycle
from urban_echo.lifecycle import state_machine as sm


@pytest.fixture
def cats(db):
    return seed(db)


def staff(db, role: Role, email: str):
    c = make_client()
    me = register(c, email, email.split("@")[0].title())
    u = db.get(User, me["id"])
    u.role = role
    db.commit()
    return c, u


def resident(email: str):
    c = make_client()
    register(c, email, email.split("@")[0].title())
    return c


def new_issue(client, cat_id, **over):
    r = client.post("/api/v1/reports", json=report_body(cat_id, **over))
    assert r.status_code == 201, r.text
    return r.json()


def act(client, issue_id, action, reason=None):
    return client.post(
        f"/api/v1/issues/{issue_id}/transitions", json={"action": action, "reason": reason}
    )


# ---- the table itself ------------------------------------------------------------------


def test_random_walks_never_leave_the_table(db, cats):
    """Property test: random actions by random actors only ever follow table edges."""
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["waste"].id)["issue_id"]
    actors = [None] + [
        User(email=f"{r.value}@x.org", display_name=r.value, password_hash="x", role=r)
        for r in Role
    ]
    rng = random.Random(4)  # noqa: S311
    issue = db.get(Issue, issue_id)
    edges = {(s, t.target, t.name) for t in sm.TRANSITIONS for s in t.sources}
    for _ in range(3000):
        t = rng.choice(sm.TRANSITIONS)
        actor = rng.choice(actors)
        before = issue.status
        try:
            sm.apply(db, issue, t.name, actor, rng.choice([None, "because"]))
        except sm.TransitionError:
            assert issue.status == before
            continue
        assert (before, issue.status, t.name) in edges
        assert sm.can_act(t, actor)
        if t.target == S.VERIFIED_RESOLVED:
            assert before == S.RESOLUTION_SUBMITTED  # never verified without a claim
    db.rollback()


def test_admins_cannot_take_system_steps():
    admin = User(email="a@x.org", display_name="A", password_hash="x", role=Role.ADMIN)
    assert not sm.can_act(sm.BY_NAME["start_watch"], admin)
    assert sm.can_act(sm.BY_NAME["confirm"], admin)


# ---- end-to-end lifecycle ----------------------------------------------------------------


def test_full_lifecycle_with_verification_and_watch(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["road-damage"].id)["issue_id"]
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    mod2, _ = staff(db, Role.MODERATOR, "mod2@example.org")
    partner, _ = staff(db, Role.PARTNER, "partner@example.org")
    fixer, _ = staff(db, Role.RESOLVER, "fixer@example.org")

    # residents cannot move status; moderators must give reasons to reject
    assert act(reporter, issue_id, "confirm").status_code == 409
    assert "reason" in act(mod, issue_id, "reject").json()["detail"]
    d = act(mod, issue_id, "confirm").json()
    assert d["status"] == "confirmed" and "moderator_reviewed" in d["evidence_levels"]
    assert [a["name"] for a in d["permissions"]["actions"]] == ["reject"]

    assert act(partner, issue_id, "acknowledge").json()["status"] == "acknowledged"
    assert act(fixer, issue_id, "start_work").json()["status"] == "in_progress"

    photo = fixer.post(
        "/api/v1/evidence", files={"file": ("f.jpg", jpeg_with_exif(), "image/jpeg")}
    ).json()
    r = fixer.post(
        f"/api/v1/issues/{issue_id}/resolutions",
        json={"note": "Pothole filled and levelled.", "evidence_ids": [photo["id"]]},
    )
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["status"] == "resolution_submitted"
    assert "resolution_verified" not in d["evidence_levels"]  # claimed is not verified
    res = d["resolution"]
    assert res["outcome"] == "pending" and res["submitted_by_me"] and len(res["photos"]) == 1
    # the fix photo is public with the issue
    assert make_client().get(res["photos"][0]["url"]).status_code == 200

    # verifying inside the 72-hour window needs community confirmation
    url = f"/api/v1/issues/{issue_id}/resolutions/{res['id']}/decision"
    early = mod.post(url, json={"outcome": "verified"})
    assert early.status_code == 409 and "challenge window" in early.json()["detail"]
    assert fixer.post(url, json={"outcome": "verified"}).status_code == 403
    for email in ("ravi@example.org", "meena@example.org"):
        new_issue(
            resident(email),
            cats["road-damage"].id,
            issue_id=issue_id,
            observation_type="looks_fixed",
        )
    d = mod.post(url, json={"outcome": "verified"}).json()
    assert d["status"] == "watching"
    assert "resolution_verified" in d["evidence_levels"]
    assert d["resolution"]["outcome"] == "verified" and d["resolution"]["confirmations"] == 2
    assert d["watch_until"] is not None

    # the problem comes back during the watch period: reopened, not a new issue
    back = new_issue(
        resident("kiran@example.org"),
        cats["road-damage"].id,
        **TEN_M_EAST,
        issue_id=issue_id,
        observation_type="still_present",
    )
    assert not back["created_issue"]
    d = mod2.get(f"/api/v1/issues/{issue_id}").json()
    assert d["status"] == "confirmed" and d["watch_until"] is None
    actions = [e["data"].get("action") for e in d["timeline"] if e["type"] == "status.changed"]
    assert actions == [
        "confirm", "acknowledge", "start_work", "submit_resolution", "verify", "start_watch",
        "reopen",
    ]  # fmt: skip


def test_resolver_who_is_admin_still_cannot_verify_own_fix(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["streetlight"].id)["issue_id"]
    admin, _ = staff(db, Role.ADMIN, "admin@example.org")
    act(admin, issue_id, "confirm")
    d = admin.post(
        f"/api/v1/issues/{issue_id}/resolutions", json={"note": "Bulb replaced by the team."}
    ).json()
    issue = db.get(Issue, issue_id)
    from urban_echo.lifecycle.models import Resolution

    res = db.get(Resolution, d["resolution"]["id"])
    res.challenge_until = datetime.now(UTC) - timedelta(hours=1)
    db.commit()
    r = admin.post(
        f"/api/v1/issues/{issue_id}/resolutions/{res.id}/decision", json={"outcome": "verified"}
    )
    assert r.status_code == 409 and "yourself" in r.json()["detail"]
    assert db.get(Issue, issue.id).status == S.RESOLUTION_SUBMITTED


def test_still_there_during_challenge_window_disputes_the_fix(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["drain-blocked"].id)["issue_id"]
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    fixer, _ = staff(db, Role.RESOLVER, "fixer@example.org")
    act(mod, issue_id, "confirm")
    fixer.post(f"/api/v1/issues/{issue_id}/resolutions", json={"note": "Drain cleared out fully."})
    new_issue(reporter, cats["drain-blocked"].id, issue_id=issue_id, observation_type="got_worse")
    d = reporter.get(f"/api/v1/issues/{issue_id}").json()
    assert d["status"] == "in_progress"
    assert d["resolution"]["outcome"] == "disputed"


def test_needs_more_evidence_sends_it_back_with_a_reason(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["waste"].id)["issue_id"]
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    fixer, _ = staff(db, Role.RESOLVER, "fixer@example.org")
    act(mod, issue_id, "confirm")
    res = fixer.post(
        f"/api/v1/issues/{issue_id}/resolutions", json={"note": "Waste collected today."}
    ).json()["resolution"]
    url = f"/api/v1/issues/{issue_id}/resolutions/{res['id']}/decision"
    assert mod.post(url, json={"outcome": "needs_more_evidence"}).status_code == 409
    d = mod.post(
        url, json={"outcome": "needs_more_evidence", "reason": "Please add a photo."}
    ).json()
    assert d["status"] == "in_progress" and d["resolution"]["outcome"] == "needs_more_evidence"


def test_watch_period_closes_after_it_passes(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["waste"].id)["issue_id"]
    issue = db.get(Issue, issue_id)
    issue.status = S.WATCHING
    issue.watch_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert lifecycle.sweep(db) == 1
    db.refresh(issue)
    assert issue.status == S.CLOSED
    ev = db.scalar(select(IssueEvent).where(IssueEvent.type == "status.changed"))
    assert ev.actor_role == "system" and ev.data["action"] == "close"


# ---- moderation -----------------------------------------------------------------------


def test_queue_puts_held_first_and_approval_makes_issue_public(db, cats):
    reporter = resident("asha@example.org")
    plain = new_issue(reporter, cats["waste"].id)
    held = new_issue(
        reporter, cats["road-damage"].id, description="Pothole, call 9876543210 about it"
    )
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    assert reporter.get("/api/v1/moderation/queue").status_code == 403
    q = mod.get("/api/v1/moderation/queue").json()
    assert [i["report_id"] for i in q["reports"]] == [held["report_id"], plain["report_id"]]
    assert q["reports"][0]["pii_flags"] == ["phone_number"]
    assert "spam" in q["reject_reasons"]

    anon = make_client()
    assert anon.get(f"/api/v1/issues/{held['issue_id']}").status_code == 404
    assert (
        mod.post(
            f"/api/v1/moderation/reports/{held['report_id']}", json={"action": "approve"}
        ).status_code
        == 204
    )
    assert anon.get(f"/api/v1/issues/{held['issue_id']}").status_code == 200


def test_rejecting_every_report_rejects_the_issue_and_appeal_restores_it(db, cats):
    reporter = resident("asha@example.org")
    out = new_issue(reporter, cats["waste"].id)
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    mod2, _ = staff(db, Role.MODERATOR, "mod2@example.org")
    url = f"/api/v1/moderation/reports/{out['report_id']}"
    assert mod.post(url, json={"action": "reject", "reason": "made_up"}).status_code == 409
    assert mod.post(url, json={"action": "reject", "reason": "spam"}).status_code == 204
    assert make_client().get(f"/api/v1/issues/{out['issue_id']}").status_code == 404

    appeal = f"/api/v1/reports/{out['report_id']}/appeal"
    assert mod.post(appeal, json={"reason": "This is a real dump, see photo."}).status_code == 404
    assert (
        reporter.post(appeal, json={"reason": "This is a real dump, see photo."}).status_code == 204
    )
    assert reporter.post(appeal, json={"reason": "Again please, it is real."}).status_code == 409
    q = mod2.get("/api/v1/moderation/queue", params={"kind": "appeals"}).json()
    assert q["reports"][0]["appeal_reason"].startswith("This is a real")

    decide = f"/api/v1/moderation/reports/{out['report_id']}/appeal"
    same = mod.post(decide, json={"overturn": True, "note": "fine by me"})
    assert same.status_code == 409 and "different moderator" in same.json()["detail"]
    assert mod2.post(decide, json={"overturn": True, "note": "Real issue"}).status_code == 204
    d = make_client().get(f"/api/v1/issues/{out['issue_id']}").json()
    assert d["status"] == "under_review"


def test_moderators_cannot_moderate_their_own_reports(db, cats):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    out = new_issue(mod, cats["waste"].id)
    r = mod.post(f"/api/v1/moderation/reports/{out['report_id']}", json={"action": "approve"})
    assert r.status_code == 409


# ---- notes and titles ------------------------------------------------------------------


def test_typed_notes_and_pii_holds(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["streetlight"].id)["issue_id"]
    other = resident("ravi@example.org")
    url = f"/api/v1/issues/{issue_id}/notes"
    assert other.post(url, json={"kind": "worse_at_night"}).status_code == 201
    assert other.post(url, json={"kind": "other"}).status_code == 422
    d = other.post(url, json={"kind": "other", "text": "Ring 9876543210 for access"}).json()
    assert [n["moderation_state"] for n in d["notes"]] == ["unreviewed", "held"]
    public = make_client().get(f"/api/v1/issues/{issue_id}").json()
    assert [n["kind"] for n in public["notes"]] == ["worse_at_night"]
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    assert len(mod.get("/api/v1/moderation/queue").json()["notes"]) == 1


def test_moderator_retitles_issue_with_reason(db, cats):
    reporter = resident("asha@example.org")
    issue_id = new_issue(reporter, cats["road-damage"].id, **HERE)["issue_id"]
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    body = {"title": "Pothole outside Echo Nagar Primary School", "reason": "Name the landmark"}
    assert reporter.patch(f"/api/v1/issues/{issue_id}", json=body).status_code == 403
    d = mod.patch(f"/api/v1/issues/{issue_id}", json=body).json()
    assert d["title"] == body["title"]
    assert d["timeline"][-1]["type"] == "issue.retitled"


def test_admin_lists_real_users_only(db, cats, admin_client):
    resident("asha@example.org")
    rows = admin_client.get("/api/v1/admin/users").json()
    assert {r["email"] for r in rows} == {"admin@example.org", "asha@example.org"}
