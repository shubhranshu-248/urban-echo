"""Speed features: timing headers, edge-cacheable public views, cached explanations."""

import pytest
from sqlalchemy import select

from tests.conftest import register
from tests.factories import report_body, seed
from urban_echo.issues.models import Issue


@pytest.fixture
def cats(db):
    return seed(db)


def test_every_response_carries_server_timing(client):
    timing = client.get("/api/v1/health").headers["server-timing"]
    assert timing.startswith("app;dur=") and "queries" in timing


def test_health_reports_regions(client):
    body = client.get("/api/v1/health").json()
    assert body["region"] == "local" and body["db_region"] == "local"


def test_public_view_is_edge_cacheable_and_ignores_the_viewer(client, cats):
    register(client)
    body = report_body(cats["waste"].id, description="Garbage dumped, call me on 98765 43210")
    held = client.post("/api/v1/reports", json=body).json()["issue_id"]
    # The signed-in reporter sees their own held issue, uncached.
    mine = client.get("/api/v1/issues?status=all")
    assert mine.json()["total"] == 1 and "vercel-cdn-cache-control" not in mine.headers
    # The public view is identical for everyone, so the CDN may cache it.
    public = client.get("/api/v1/issues?status=all&public=1")
    assert public.json()["total"] == 0
    assert "s-maxage" not in public.headers["cache-control"]
    assert public.headers["vercel-cdn-cache-control"].startswith("max-age=")
    assert client.get(f"/api/v1/issues/{held}?public=1").status_code == 404


def test_shared_lists_are_cacheable(client, cats):
    assert "vercel-cdn-cache-control" in client.get("/api/v1/categories").headers
    assert "vercel-cdn-cache-control" in client.get("/api/v1/areas").headers


def test_explanation_is_cached_on_write_and_served(client, cats, db):
    register(client)
    out = client.post("/api/v1/reports", json=report_body(cats["road-damage"].id)).json()
    issue = db.scalar(select(Issue).where(Issue.id == out["issue_id"]))
    assert issue is not None and issue.explain is not None
    detail = client.get(f"/api/v1/issues/{issue.id}").json()
    assert [p["key"] for p in detail["priority_parts"]] == [
        p["key"] for p in issue.explain["priority"]
    ]
    assert detail["severity_parts"] == issue.explain["severity"]


def test_list_total_matches_without_a_count_query(client, cats):
    register(client)
    client.post("/api/v1/reports", json=report_body(cats["road-damage"].id))
    page = client.get("/api/v1/issues?limit=1").json()
    assert page["total"] == 1 and len(page["items"]) == 1
    assert client.get("/api/v1/issues?limit=1&offset=5").json() == {"items": [], "total": 1}
