"""Scenario generator (upgrade U20): a synthetic Echo Nagar with known true links.

Each generated report belongs to a known real-world "problem", so we can measure how
well the matching engine reconnects reports to the right issue. It also fills the demo.

Usage:
    uv run python scripts/scenario.py evaluate [--reports 300] [--seed 7]
        Runs the scenario, prints precision and recall, then removes the synthetic data.
    uv run python scripts/scenario.py seed-demo
        Adds the scenario as clearly labelled demo data, once (skips if present).
    uv run python scripts/scenario.py remove-demo
"""

import argparse
import math
import random
import secrets
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, func, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from scripts import demo_lifecycle  # noqa: E402
from urban_echo.connect import service as connect  # noqa: E402
from urban_echo.connect.models import IssueLink  # noqa: E402
from urban_echo.core.security import hash_password  # noqa: E402
from urban_echo.identity.models import Role, User, UserStatus  # noqa: E402
from urban_echo.issues import service as issues  # noqa: E402
from urban_echo.issues.models import Issue, IssueEvent, IssueStatus  # noqa: E402
from urban_echo.reports.models import ObservationType, Report  # noqa: E402
from urban_echo.reports.schemas import ReportCreateIn  # noqa: E402
from urban_echo.reports.service import create_report  # noqa: E402
from urban_echo.taxonomy.models import Category  # noqa: E402

DEMO_EMAIL_DOMAIN = "demo.urban-echo.invalid"
# Inside the Echo Nagar demo polygon, with a margin.
BOUNDS = (21.1395, 79.0795, 21.1525, 79.0975)  # min_lat, min_lng, max_lat, max_lng
DAYS = 75

LANDMARKS = [
    "the temple",
    "the school gate",
    "the bus stop",
    "the chai stall",
    "the pharmacy",
    "Lane 4",
    "the water tank",
    "the park entrance",
    "the market corner",
    "the post office",
    "the flour mill",
    "the community hall",
    "the petrol pump",
    "the mosque",
    "Ganesh Chowk",
]
TEMPLATES: dict[str, list[str]] = {
    "road-damage": [
        "Deep pothole near {l}, bikes swerve to avoid it.",
        "Road surface broken near {l}, big pothole getting worse.",
        "Pothole near {l} fills with water and people trip at night.",
        "Huge crater in the road near {l}.",
    ],
    "streetlight": [
        "Streetlight near {l} not working for days.",
        "Light pole near {l} is dark, whole stretch unlit.",
        "Street lamp near {l} keeps flickering and goes off.",
    ],
    "waste": [
        "Garbage dumped near {l}, smells terrible.",
        "Overflowing bin near {l}, waste spilling on the road.",
        "Pile of trash near {l}, dogs scattering it.",
    ],
    "drain-blocked": [
        "Drain near {l} is blocked and overflowing.",
        "Clogged drain near {l}, dirty water on the road.",
        "Blocked gutter near {l}, mosquitoes everywhere.",
    ],
    "water-leak": [
        "Water pipe leaking near {l}, wasting water all day.",
        "Leak from the pipeline near {l}, road always wet.",
    ],
    "footpath-damage": [
        "Footpath slabs broken near {l}, hard to walk.",
        "Missing cover on the footpath near {l}, dangerous.",
    ],
    "public-space": [
        "Park near {l} neglected, broken benches and swings.",
        "Public ground near {l} full of debris and broken equipment.",
    ],
}
CATEGORY_WEIGHTS = {
    "road-damage": 5, "streetlight": 4, "waste": 5, "drain-blocked": 3,
    "water-leak": 2, "footpath-damage": 2, "public-space": 1,
}  # fmt: skip
FOLLOW_UP_TEXT = {
    ObservationType.STILL_PRESENT: "Still there near {l}.",
    ObservationType.GOT_WORSE: "Getting worse near {l}, needs attention soon.",
}


@dataclass
class Problem:
    id: int
    category: str
    lat: float
    lng: float
    landmark: str
    start: float  # days ago
    closed: bool = False
    recurs_of: int | None = None  # a problem fixed earlier at this same spot
    issue_id: int | None = None
    reports: list[tuple[float, float, float, str]] = field(default_factory=list)


@dataclass
class Result:
    reports: int = 0
    with_existing: int = 0  # reports whose true problem already had an open issue
    top_strong: int = 0
    top_strong_correct: int = 0
    recall_hits: int = 0
    linked: int = 0
    duplicates_created: int = 0
    recurrences: int = 0
    mistakes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def precision(self) -> float:
        return self.top_strong_correct / self.top_strong if self.top_strong else 1.0

    @property
    def recall(self) -> float:
        return self.recall_hits / self.with_existing if self.with_existing else 1.0


def _offset(lat: float, lng: float, metres: float, bearing: float) -> tuple[float, float]:
    dlat = metres * math.cos(bearing) / 111_320
    dlng = metres * math.sin(bearing) / (111_320 * math.cos(math.radians(lat)))
    return lat + dlat, lng + dlng


def _metres(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    dy = (lat2 - lat1) * 111_320
    dx = (lng2 - lng1) * 111_320 * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


def build(rng: random.Random, radii: dict[str, int], target_reports: int) -> list[Problem]:
    cats = list(CATEGORY_WEIGHTS)
    weights = [CATEGORY_WEIGHTS[c] for c in cats]
    problems: list[Problem] = []
    count = 0
    while count < target_reports:
        cat = rng.choices(cats, weights)[0]
        if problems and rng.random() < 0.15:
            # A hard case: a second, different problem of the same kind just outside radius.
            base = rng.choice(problems)
            cat = base.category
            lat, lng = _offset(
                base.lat, base.lng, radii[cat] * rng.uniform(2.5, 4), rng.uniform(0, 6.28)
            )
        else:
            # Ground truth only calls two same-kind problems "different" when they are at
            # least two match radii apart; closer than that, residents would call them one.
            for _ in range(50):
                lat = rng.uniform(BOUNDS[0], BOUNDS[2])
                lng = rng.uniform(BOUNDS[1], BOUNDS[3])
                if all(
                    q.category != cat or _metres(q.lat, q.lng, lat, lng) >= 2 * radii[cat]
                    for q in problems
                ):
                    break
        p = Problem(len(problems), cat, lat, lng, rng.choice(LANDMARKS), rng.uniform(5, DAYS))
        n = min(1 + int(rng.expovariate(0.7)), 6)
        for i in range(n):
            ago = p.start - (0 if i == 0 else rng.uniform(0, p.start * 0.9))
            # GPS and pin placement noise: usually inside the radius, sometimes beyond.
            spread = radii[cat] * (
                rng.uniform(0, 0.7) if rng.random() < 0.85 else rng.uniform(0.7, 1.4)
            )
            rlat, rlng = _offset(lat, lng, spread, rng.uniform(0, 6.28))
            landmark = p.landmark if rng.random() < 0.7 else rng.choice(LANDMARKS)
            text = rng.choice(TEMPLATES[cat]).format(l=landmark)
            p.reports.append((ago, rlat, rlng, text))
        problems.append(p)
        count += n
    # A few problems were fixed and then came back at the same spot (recurrences).
    for p in rng.sample(problems, k=max(1, len(problems) // 12)):
        if p.start > 35:
            back = Problem(len(problems), p.category, p.lat, p.lng, p.landmark, rng.uniform(1, 10))
            back.recurs_of = p.id
            # Nobody reports the old problem after it was fixed.
            p.reports = [r for r in p.reports if r[0] > back.start + 5] or p.reports[:1]
            text = rng.choice(TEMPLATES[p.category]).format(l=p.landmark)
            back.reports.append((back.start, p.lat, p.lng, "Again: " + text))
            problems.append(back)
    return problems


def _demo_users(db: Session, n: int) -> list[User]:
    secret_hash = hash_password(secrets.token_urlsafe(24))  # nobody can sign in as these
    users = []
    for i in range(n):
        email = f"resident-{i:03d}@{DEMO_EMAIL_DOMAIN}"
        u = db.scalar(select(User).where(User.email == email))
        if u is None:
            u = User(
                email=email,
                display_name=f"Demo resident {i} (synthetic)",
                password_hash=secret_hash,
                role=Role.RESIDENT,
                status=UserStatus.SUSPENDED,
            )
            db.add(u)
        users.append(u)
    db.commit()
    return users


def _backdate(db: Session, issue_id: int, report_id: int, when: datetime, created: bool) -> None:
    db.execute(update(Report).where(Report.id == report_id).values(created_at=when))
    db.execute(
        update(IssueEvent)
        .where(IssueEvent.issue_id == issue_id, IssueEvent.created_at > when)
        .values(created_at=when)
    )
    values: dict[str, Any] = {"last_observed_at": when, "updated_at": when}
    if created:
        values["created_at"] = when
    db.execute(update(Issue).where(Issue.id == issue_id).values(**values))
    db.commit()


def run(db: Session, *, reports: int = 300, seed: int = 7) -> Result:
    rng = random.Random(seed)  # noqa: S311 (simulation, not security)
    cats = {c.slug: c for c in db.scalars(select(Category))}
    radii = {slug: c.match_radius_m for slug, c in cats.items()}
    problems = build(rng, radii, reports)
    users = _demo_users(db, 40)
    now = datetime.now(UTC)
    by_id = {p.id: p for p in problems}

    events = sorted(
        ((ago, p.id, i) for p in problems for i, (ago, *_rest) in enumerate(p.reports)),
        reverse=True,  # oldest first
    )
    out = Result()
    for ago, pid, i in events:
        p = by_id[pid]
        if p.recurs_of is not None and i == 0:
            _resolve(db, by_id[p.recurs_of], now - timedelta(days=ago + 3))
        _, lat, lng, text = p.reports[i]
        user = users[rng.randrange(len(users))]
        cat = cats[p.category]
        candidates = connect.find_candidates(
            db, user, lat=lat, lng=lng, category_id=cat.id, description=text
        )
        open_issue = p.issue_id if not p.closed else None
        top = candidates[0] if candidates else None
        out.reports += 1
        if open_issue is not None:
            out.with_existing += 1
        if top is not None and top.scored.band == "strong":
            out.top_strong += 1
            if top.issue.id == open_issue:
                out.top_strong_correct += 1
                out.recall_hits += 1
            else:
                out.mistakes.append(
                    {"category": p.category, "had_issue": open_issue is not None,
                     "metres": round(top.distance_m), **top.scored.as_dict()}
                )  # fmt: skip
        link = top.issue.id if top is not None and top.scored.band == "strong" else None
        obs = ObservationType.NEW
        if link is not None:
            obs = rng.choice([ObservationType.STILL_PRESENT, ObservationType.GOT_WORSE])
            out.linked += 1
        elif open_issue is not None:
            out.duplicates_created += 1
        flags = [h["key"] for h in cat.hazard_flags if rng.random() < 0.3]
        result = create_report(
            db,
            user,
            ReportCreateIn(
                category_id=cat.id,
                description=text,
                lat=lat,
                lng=lng,
                hazard_flags=flags,
                observation_type=obs,
                issue_id=link,
                idempotency_key=uuid.uuid4(),
                match_reason={"source": "scenario", "rank": 0} if link else None,
            ),
            synthetic=True,
        )
        if result.created_issue and p.issue_id is None:
            p.issue_id = result.issue.id
        _backdate(
            db, result.issue.id, result.report.id, now - timedelta(days=ago), result.created_issue
        )
    out.recurrences = db.scalar(select(func.count()).where(IssueLink.type == "recurrence")) or 0
    for issue in db.scalars(select(Issue).where(Issue.synthetic.is_(True))):
        issues.refresh(db, issue)
    db.commit()
    return out


def _resolve(db: Session, p: Problem, when: datetime) -> None:
    """Simulated, clearly labelled fix so the demo can show a recurrence."""
    p.closed = True
    if p.issue_id is None:
        return
    issue = db.get(Issue, p.issue_id)
    if issue is None or issue.status == IssueStatus.CLOSED:
        return
    demo_lifecycle.fix(db, issue, when)
    db.commit()


def remove_demo(db: Session) -> int:
    ids = list(db.scalars(select(Issue.id).where(Issue.synthetic.is_(True))))
    synthetic_reports = select(Report.id).where(Report.synthetic.is_(True))
    db.execute(delete(Report).where(Report.id.in_(synthetic_reports)))
    # Real reports never attach to synthetic issues in tests; in the demo they might,
    # so such issues are kept (they have a real resident's report).
    keep = set(db.scalars(select(Report.issue_id).where(Report.issue_id.in_(ids))))
    db.execute(delete(Issue).where(Issue.id.in_(set(ids) - keep)))
    db.execute(delete(User).where(User.email.like(f"%@{DEMO_EMAIL_DOMAIN}")))
    db.commit()
    return len(ids) - len(keep)


def main() -> None:
    from urban_echo.core.db import get_sessionmaker  # noqa: PLC0415

    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["evaluate", "seed-demo", "remove-demo"])
    ap.add_argument("--reports", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    with get_sessionmaker()() as db:
        if args.command == "remove-demo":
            print(f"Removed {remove_demo(db)} synthetic issues.")
            return
        if args.command == "seed-demo" and db.scalar(
            select(Issue.id).where(Issue.synthetic.is_(True)).limit(1)
        ):
            n = demo_lifecycle.simulate(db, random.Random(args.seed))  # noqa: S311
            demo_lifecycle.label_existing(db)
            demo_lifecycle.assign_crew(db)
            print(f"Demo data already present; gave {n} issues a simulated history.")
            return
        r = run(db, reports=args.reports, seed=args.seed)
        print(
            f"reports={r.reports} linked={r.linked} duplicates_created={r.duplicates_created} "
            f"recurrences={r.recurrences}\n"
            f"strong-band precision={r.precision:.3f} recall={r.recall:.3f} "
            f"(of {r.with_existing} reports whose issue already existed)"
        )
        for m in r.mistakes[:12]:
            print("  wrong strong match:", m)
        if args.command == "evaluate":
            remove_demo(db)
        else:
            n = demo_lifecycle.simulate(db, random.Random(args.seed))  # noqa: S311
            print(f"Gave {n} demo issues a simulated history.")
            demo_lifecycle.assign_crew(db)


if __name__ == "__main__":
    main()
