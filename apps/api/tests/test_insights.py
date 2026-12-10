"""Neighbourhood Pulse and the city activity feed: public, aggregate, no people."""

import pytest
from sqlalchemy import select

from tests.conftest import make_client, register
from tests.factories import report_body, seed
from urban_echo.insights.service import HOTSPOT_MIN_ISSUES
from urban_echo.issues.models import Issue, IssueStatus


@pytest.fixture
def cats(db):
    return seed(db)


def _report(client, cat, lat, lng, text="Deep pothole near the school gate, water collects."):
    r = client.post("/api/v1/reports", json=report_body(cat.id, lat=lat, lng=lng, description=text))
    assert r.status_code == 201, r.text
    return r.json()


def test_pulse_counts_and_connected_reports(client, cats):
    register(client)
    first = _report(client, cats["road-damage"], 21.1460, 79.0880)
    other = make_client()
    register(other, "bina@example.org", "Bina")
    body = report_body(
        cats["road-damage"].id, issue_id=first["issue_id"], observation_type="still_present"
    )
    assert other.post("/api/v1/reports", json=body).status_code == 201

    r = make_client().get("/api/v1/pulse")
    assert r.status_code == 200
    assert r.headers["vercel-cdn-cache-control"].startswith("max-age=")
    pulse = r.json()
    assert pulse["counts"]["open"] == 1
    assert pulse["counts"]["reports_total"] == 2
    assert pulse["counts"]["reports_connected"] == 1  # one duplicate avoided
    assert len(pulse["weekly"]) == 12 and pulse["weekly"][-1]["reported"] == 2
    assert pulse["categories"][0]["slug"] == "road-damage"
    assert pulse["synthetic_share"] == 0.0


def test_hotspots_hide_small_cells(client, cats):
    register(client)
    texts = ["Pothole one by the gate.", "Streetlight out by the gate.", "Garbage pile by gate."]
    for cat, text in zip(["road-damage", "streetlight", "waste"], texts, strict=True):
        _report(client, cats[cat], 21.1460, 79.0880, text)
    assert make_client().get("/api/v1/pulse").json()["hotspots"][0]["issues"] == 3

    # Two issues alone in a far cell are never shown.
    _report(client, cats["road-damage"], 21.1700, 79.1200, "Another pothole far away.")
    _report(client, cats["waste"], 21.1701, 79.1201, "Another garbage pile far away.")
    spots = make_client().get("/api/v1/pulse").json()["hotspots"]
    assert all(h["issues"] >= HOTSPOT_MIN_ISSUES for h in spots) and len(spots) == 1


def test_pulse_excludes_hidden_issues_and_unknown_area(client, cats):
    register(client)
    body = report_body(cats["waste"].id, description="Garbage dumped, call me on 98765 43210")
    client.post("/api/v1/reports", json=body)
    assert make_client().get("/api/v1/pulse").json()["counts"]["issues_total"] == 0
    assert make_client().get("/api/v1/pulse?area=nowhere").status_code == 404


def test_activity_feed_is_public_and_nameless(client, cats, db):
    register(client)
    out = _report(client, cats["road-damage"], 21.1460, 79.0880)
    issue = db.scalar(select(Issue).where(Issue.id == out["issue_id"]))
    assert issue is not None and issue.status == IssueStatus.SUBMITTED
    feed = make_client().get("/api/v1/activity").json()
    assert feed[0]["kind"] == "reported" and feed[0]["issue_id"] == issue.id
    assert set(feed[0]) == {"kind", "issue_id", "ref", "title", "category_slug", "at"}
