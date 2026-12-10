"""Milestone 3 gate: the matching engine reconnects synthetic reports to the right issue."""

from sqlalchemy import func, select

from scripts.scenario import remove_demo, run  # type: ignore[import-not-found]
from tests.conftest import make_client
from tests.factories import seed
from urban_echo.connect.models import MatchCandidate
from urban_echo.issues.models import Issue


def test_scenario_meets_matching_quality_gate(db):
    seed(db)
    r = run(db, reports=300, seed=7)
    assert r.reports >= 300
    # Strong suggestions must be right most of the time, and find most true matches.
    assert r.precision >= 0.85, r.mistakes[:5]
    assert r.recall >= 0.85
    assert r.recurrences >= 1
    assert db.scalar(select(func.count()).select_from(MatchCandidate)) > 0

    # Synthetic data is labelled everywhere it shows.
    page = make_client().get("/api/v1/issues", params={"status": "all", "limit": 500}).json()
    assert page["total"] > 0 and all(i["synthetic"] for i in page["items"])
    assert page["items"][0]["priority"] >= page["items"][-1]["priority"]

    assert remove_demo(db) > 0
    assert db.scalar(select(func.count()).select_from(Issue)) == 0
