"""Milestone 3: matching engine, logged decisions, typed links, recurrence and priority."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from scripts.seed import seed_places  # type: ignore[import-not-found]
from tests.conftest import make_client, register
from tests.factories import HERE, ONE_KM_AWAY, TEN_M_EAST, report_body, seed
from urban_echo.connect import matching
from urban_echo.connect.models import IssueLink, MatchCandidate
from urban_echo.issues.models import Issue, IssueStatus, PrioritySnapshot
from urban_echo.issues.priority import compute, support_value


@pytest.fixture
def cats(db):
    return seed(db)


def _report(client, cat_id, **over):
    r = client.post("/api/v1/reports", json=report_body(cat_id, **over))
    assert r.status_code == 201, r.text
    return r.json()


# ---- pure signal functions ---------------------------------------------------------


def test_distance_score_full_inside_radius_then_linear():
    assert matching.distance_score(10, 15) == 1.0
    assert matching.distance_score(30, 15) == pytest.approx(0.5)
    assert matching.distance_score(45, 15) == 0.0
    assert matching.distance_score(500, 15) == 0.0


def test_category_relations():
    assert matching.category_score("waste", "waste") == 1.0
    assert matching.category_score("drain-blocked", "water-leak") == 0.5
    assert matching.category_score("streetlight", "road-damage") == 0.0


def test_text_weight_is_shared_out_when_no_description():
    with_text = matching.combine(1.0, 1.0, 0.0, 1.0)
    without = matching.combine(1.0, 1.0, None, 1.0)
    assert without.total == 1.0 and without.band == "strong"
    assert with_text.total == pytest.approx(0.8)


def test_strong_band_requires_same_category():
    s = matching.combine(1.0, 0.0, 1.0, 1.0)
    assert s.total == pytest.approx(0.75)
    assert s.band == "possible"
    assert matching.combine(1.0, 0.5, 1.0, 1.0).band == "possible"


def test_words_ignore_stopwords_and_light_stemming():
    assert matching.shared_words(
        "Pothole near the school gate", ["potholes by school", "the gate is fine"]
    ) == ["gate", "pothole", "school"]


# ---- nearby endpoint ------------------------------------------------------------------


def test_nearby_ranks_and_explains_candidates(client, cats):
    register(client)
    road = _report(client, cats["road-damage"].id)
    _report(client, cats["streetlight"].id, description="Streetlight flickers all night long")
    far = _report(client, cats["road-damage"].id, **ONE_KM_AWAY)

    out = client.get(
        "/api/v1/issues/nearby",
        params={
            **TEN_M_EAST,
            "category_id": cats["road-damage"].id,
            "q": "Big pothole by the school gate",
        },
    ).json()
    ids = [c["id"] for c in out]
    assert ids[0] == road["issue_id"]
    assert far["issue_id"] not in ids  # outside the search radius
    top = out[0]
    assert top["match_band"] == "strong"
    assert top["match_score"] >= 75
    keys = [r["key"] for r in top["match_reasons"]]
    assert keys[:2] == ["distance", "same_category"]
    words = next(r for r in top["match_reasons"] if r["key"] == "shared_words")["words"]
    assert "pothole" in words and "school" in words
    # a streetlight right there is shown, but never as a strong match for a pothole
    lamp = next(c for c in out if c["category_slug"] == "streetlight")
    assert lamp["match_band"] != "strong"


def test_held_report_text_never_feeds_shared_words(client, cats):
    register(client)
    _report(client, cats["waste"].id, description="Garbage pile, call 9876543210 for details")
    out = client.get(
        "/api/v1/issues/nearby",
        params={**HERE, "category_id": cats["waste"].id, "q": "garbage pile call details"},
    ).json()
    # the issue is limited (held), so an anonymous-equivalent viewer sees nothing at all
    assert out == [] or all(r["key"] != "shared_words" for c in out for r in c["match_reasons"])


# ---- logged decisions -----------------------------------------------------------------


def test_every_report_logs_candidates_and_the_decision(client, cats, db):
    register(client)
    first = _report(client, cats["road-damage"].id)
    other = make_client()
    register(other, "ravi@example.org", "Ravi")
    linked = _report(
        other,
        cats["road-damage"].id,
        **TEN_M_EAST,
        issue_id=first["issue_id"],
        observation_type="still_present",
        match_reason={"rank": 0, "shown": 1},
    )
    assert not linked["created_issue"]
    rows = list(
        db.scalars(select(MatchCandidate).where(MatchCandidate.report_id == linked["report_id"]))
    )
    assert len(rows) == 1
    assert rows[0].decision == "accepted" and rows[0].band == "strong"
    assert rows[0].weights_version == matching.WEIGHTS_VERSION

    new = _report(client, cats["road-damage"].id, **TEN_M_EAST)  # chose "none of these"
    rejected = list(
        db.scalars(select(MatchCandidate).where(MatchCandidate.report_id == new["report_id"]))
    )
    assert [r.decision for r in rejected] == ["rejected"]

    detail = client.get(f"/api/v1/issues/{first['issue_id']}").json()
    assert detail["report_count"] == 2


def test_link_reason_stores_server_score(client, cats, db):
    from urban_echo.reports.models import Report

    register(client)
    first = _report(client, cats["waste"].id)
    other = make_client()
    register(other, "ravi@example.org", "Ravi")
    linked = _report(
        other, cats["waste"].id, issue_id=first["issue_id"], observation_type="got_worse"
    )
    report = db.get(Report, linked["report_id"])
    assert report.link_reason["score"]["band"] == "strong"
    assert report.link_reason["reasons"][0]["key"] == "distance"


# ---- typed links and recurrence --------------------------------------------------------


def test_moderator_links_duplicates_without_merging(client, cats, admin_client, db):
    register(client)
    a = _report(client, cats["streetlight"].id)["issue_id"]
    b = _report(client, cats["streetlight"].id, **ONE_KM_AWAY)["issue_id"]

    assert (
        client.post(
            f"/api/v1/issues/{b}/links",
            json={"to_issue_id": a, "type": "duplicate", "reason": "same pole"},
        ).status_code
        == 403
    )
    r = admin_client.post(
        f"/api/v1/issues/{b}/links",
        json={"to_issue_id": a, "type": "duplicate", "reason": "same pole"},
    )
    assert r.status_code == 201, r.text
    again = admin_client.post(
        f"/api/v1/issues/{a}/links", json={"to_issue_id": b, "type": "duplicate", "reason": "x y z"}
    )
    assert again.status_code == 409
    assert (
        admin_client.post(
            f"/api/v1/issues/{a}/links",
            json={"to_issue_id": a, "type": "related", "reason": "self"},
        ).status_code
        == 409
    )

    # both issues and all reports remain; each shows the link and a timeline event
    assert db.scalar(select(func.count()).select_from(Issue)) == 2
    da = client.get(f"/api/v1/issues/{a}").json()
    db_ = client.get(f"/api/v1/issues/{b}").json()
    assert da["links"][0]["direction"] == "to" and da["links"][0]["issue_id"] == b
    assert db_["links"][0]["direction"] == "from" and db_["links"][0]["type"] == "duplicate"
    assert "link.duplicate" in [e["type"] for e in da["timeline"]]


def test_new_report_where_a_fix_was_verified_becomes_a_recurrence(client, cats, db):
    register(client)
    old_id = _report(client, cats["drain-blocked"].id)["issue_id"]
    old = db.get(Issue, old_id)
    old.status = IssueStatus.VERIFIED_RESOLVED
    old.resolved_at = datetime.now(UTC) - timedelta(days=20)
    db.commit()

    new = _report(client, cats["drain-blocked"].id, **TEN_M_EAST)
    assert new["created_issue"]
    link = db.scalar(select(IssueLink).where(IssueLink.from_issue_id == new["issue_id"]))
    assert link.type == "recurrence" and link.to_issue_id == old_id
    d = client.get(f"/api/v1/issues/{new['issue_id']}").json()
    assert d["recurrence_count"] == 1
    rec = next(p for p in d["priority_parts"] if p["key"] == "recurrence")
    assert rec["value"] == 40


def test_old_fix_outside_window_is_not_a_recurrence(client, cats, db):
    register(client)
    old_id = _report(client, cats["waste"].id)["issue_id"]
    old = db.get(Issue, old_id)
    old.status = IssueStatus.CLOSED
    old.resolved_at = datetime.now(UTC) - timedelta(days=cats["waste"].recurrence_window_days + 5)
    db.commit()
    new = _report(client, cats["waste"].id)
    assert db.scalar(select(IssueLink).where(IssueLink.from_issue_id == new["issue_id"])) is None


# ---- priority ---------------------------------------------------------------------------


def test_support_needs_more_reporters_in_busy_areas():
    assert support_value(2, 4) > support_value(2, 400)
    assert support_value(0, 10) == 0


def test_priority_parts_add_up_and_weights_sum_to_one():
    total, parts = compute(
        severity=80,
        confidence=50,
        reporters=3,
        active_reporters_in_area=10,
        days_open=30,
        places=[("school", "S", 40.0), ("school", "T", 90.0)],
        recurrences=1,
    )
    assert sum(p.weight for p in parts) == pytest.approx(1.0)
    assert total == round(sum(p.points for p in parts))
    ctx = next(p for p in parts if p.key == "context")
    assert ctx.value == 35 and len(ctx.detail["places"]) == 1  # each kind counted once


def test_issue_near_school_ranks_higher_and_snapshots_are_kept(client, cats, db):
    seed_places(db)
    db.commit()
    register(client)
    near_school = _report(client, cats["road-damage"].id)["issue_id"]  # HERE is ~90 m from it
    far = _report(client, cats["road-damage"].id, **ONE_KM_AWAY)["issue_id"]

    items = client.get("/api/v1/issues").json()["items"]
    assert [i["id"] for i in items] == [near_school, far]  # default sort is priority
    d = client.get(f"/api/v1/issues/{near_school}").json()
    ctx = next(p for p in d["priority_parts"] if p["key"] == "context")
    assert ctx["detail"]["places"][0]["kind"] in {"school", "bus_stop"}
    assert "add_photo" in d["priority_hints"]
    assert d["priority"] == round(sum(p["points"] for p in d["priority_parts"]))

    other = make_client()
    register(other, "ravi@example.org", "Ravi")
    _report(other, cats["road-damage"].id, issue_id=near_school, observation_type="still_present")
    snaps = list(
        db.scalars(select(PrioritySnapshot).where(PrioritySnapshot.issue_id == near_school))
    )
    assert len(snaps) == 2 and snaps[1].total > snaps[0].total
