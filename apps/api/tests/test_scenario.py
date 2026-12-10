"""Milestone 3 gate: the matching engine reconnects synthetic reports to the right issue."""

import random
from datetime import UTC, datetime

from sqlalchemy import func, select

from scripts import demo_lifecycle  # type: ignore[import-not-found]
from scripts.scenario import remove_demo, run  # type: ignore[import-not-found]
from tests.conftest import make_client
from tests.factories import seed
from urban_echo.connect.models import MatchCandidate
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus
from urban_echo.lifecycle import state_machine as sm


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

    # The demo lifecycle walks issues along real state-machine edges, labelled.
    rng = random.Random(7)  # noqa: S311
    assert demo_lifecycle.simulate(db, rng) > 0
    assert demo_lifecycle.simulate(db, rng) == 0  # idempotent
    statuses = {s for (s,) in db.execute(select(Issue.status)).all()}
    assert {
        IssueStatus.CONFIRMED,
        IssueStatus.WATCHING,
        IssueStatus.RESOLUTION_SUBMITTED,
    } <= statuses
    moves = db.scalars(select(IssueEvent).where(IssueEvent.type == "status.changed")).all()
    for e in moves:
        t = sm.BY_NAME[e.data["action"]]
        assert e.to_status == t.target.value
        assert e.from_status in {s.value for s in t.sources}
        assert e.created_at <= datetime.now(UTC)
        if e.data.get("simulated"):
            assert e.reason is not None and "simulated" in e.reason
    pulse = make_client().get("/api/v1/pulse").json()
    assert pulse["durability"]["verified"] > 0 and pulse["synthetic_share"] == 1.0

    assert remove_demo(db) > 0
    assert db.scalar(select(func.count()).select_from(Issue)) == 0
