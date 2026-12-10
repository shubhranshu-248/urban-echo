"""Transparency hub: scorecards and open data carry only public, non-identifying data."""

import csv
import io
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from tests.factories import seed
from tests.test_lifecycle import act, new_issue, resident, staff
from urban_echo.identity.models import Role
from urban_echo.issues.models import Issue, IssueEvent, Visibility


@pytest.fixture
def cats(db):
    return seed(db)


def test_scorecard_counts_acknowledgments_against_targets(db, cats, client):
    mod, _ = staff(db, Role.MODERATOR, "mod@example.org")
    partner, _ = staff(db, Role.PARTNER, "ward@example.org")
    asha = resident("asha@example.org")
    quick = new_issue(asha, cats["waste"].id)["issue_id"]
    slow = new_issue(asha, cats["waste"].id, description="Garbage pile behind the market.")
    slow = slow["issue_id"]
    for i in (quick, slow):
        act(mod, i, "confirm")
    db.execute(
        update(IssueEvent)
        .where(IssueEvent.issue_id == slow, IssueEvent.to_status == "confirmed")
        .values(created_at=datetime.now(UTC) - timedelta(days=3))
    )
    db.commit()
    for i in (quick, slow):
        act(partner, i, "acknowledge")

    card = client.get("/api/v1/transparency/scorecard").json()
    waste = next(c for c in card["categories"] if c["slug"] == "waste")
    assert waste["targets"]["ack_hours"] == 24
    assert waste["open"] == 2
    assert (waste["acknowledged"], waste["acknowledged_on_time"]) == (2, 1)
    assert card["simulated_targets"] is True


def test_open_data_has_no_people_or_free_text_and_skips_private_issues(db, cats, client):
    asha = resident("asha@example.org")
    shown = new_issue(asha, cats["road-damage"].id, description="Deep pothole by Asha's house")
    hidden = new_issue(asha, cats["streetlight"].id)["issue_id"]
    db.execute(update(Issue).where(Issue.id == hidden).values(visibility=Visibility.LIMITED))
    db.commit()

    r = client.get("/api/v1/open-data/issues.csv")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert "Vercel-CDN-Cache-Control" in r.headers
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert [row["ref"] for row in rows] == [f"UE-{shown['issue_id']:05d}"]
    assert "Asha" not in r.text and "pothole" not in r.text.lower()
    assert set(rows[0]) >= {"category", "status", "lat", "lng", "synthetic"}

    geo = client.get("/api/v1/open-data/issues.geojson").json()
    assert geo["license"] == "CC BY 4.0"
    assert len(geo["features"]) == 1
    assert geo["features"][0]["geometry"]["type"] == "Point"
