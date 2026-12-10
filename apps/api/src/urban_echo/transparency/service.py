"""Transparency hub: service scorecards and open data, from public issues only.

Scorecards are per category, which stands in for the department responsible. Every
number says what it counts; targets are the simulated ones the partner board uses.
Open data carries no reporter, no free text and only the public (approximate where
sensitive) location.
"""

import csv
import io
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import Float, Integer, cast, func, select
from sqlalchemy.orm import Session

from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueEvent
from urban_echo.issues.service import visible_issues
from urban_echo.taxonomy.models import Category

WINDOW_DAYS = 90
DURABILITY_AFTER_DAYS = 30
DURABILITY_WINDOW_DAYS = 180
OPEN_DATA_LIMIT = 5000
LICENSE = "CC BY 4.0"


def scorecard(db: Session, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    since = now - timedelta(days=WINDOW_DAYS)
    public = visible_issues(None)
    cats = db.scalars(
        select(Category).where(Category.is_active).order_by(Category.sort_order)
    ).all()

    open_rows = db.execute(
        select(Issue.category_id, Issue.created_at, Issue.recurrence_count).where(
            public, Issue.status.in_(OPEN_STATUSES)
        )
    ).all()
    events = db.execute(
        select(
            IssueEvent.issue_id,
            Issue.category_id,
            IssueEvent.to_status,
            IssueEvent.data["action"].astext,
            IssueEvent.created_at,
        )
        .join(Issue, Issue.id == IssueEvent.issue_id)
        .where(
            public,
            IssueEvent.type == "status.changed",
            IssueEvent.created_at >= now - timedelta(days=DURABILITY_WINDOW_DAYS + WINDOW_DAYS),
        )
        .order_by(IssueEvent.issue_id, IssueEvent.created_at)
    ).all()

    by_issue: dict[int, list[tuple[str | None, str | None, datetime]]] = defaultdict(list)
    cat_of: dict[int, int] = {}
    for issue_id, cat_id, to, action, at in events:
        by_issue[issue_id].append((to, action, at))
        cat_of[issue_id] = cat_id

    stats: dict[int, dict[str, Any]] = defaultdict(
        lambda: {"ack": [], "fix_days": [], "verified": [], "held": 0, "tested": 0}
    )
    for issue_id, evs in by_issue.items():
        s = stats[cat_of[issue_id]]
        confirmed_at: datetime | None = None
        acked_at: datetime | None = None
        for i, (to, _action, at) in enumerate(evs):
            if to == "confirmed":
                confirmed_at, acked_at = at, None
            elif to == "acknowledged":
                acked_at = at
                if confirmed_at and at >= since:
                    s["ack"].append((at - confirmed_at).total_seconds() / 3600)
            elif to == "verified_resolved":
                # Same clock as the partner board: the fix is due from acknowledgment.
                start = acked_at or confirmed_at
                if start and at >= since:
                    s["fix_days"].append((at - start).total_seconds() / 86400)
                if (
                    now - timedelta(days=DURABILITY_WINDOW_DAYS)
                    <= at
                    <= now - timedelta(days=DURABILITY_AFTER_DAYS)
                ):
                    s["tested"] += 1
                    s["held"] += not any(a == "reopen" for _, a, _ in evs[i + 1 :])

    open_by_cat: dict[int, list[float]] = defaultdict(list)
    recurring: dict[int, int] = defaultdict(int)
    for cat_id, created, recur in open_rows:
        open_by_cat[cat_id].append((now - created).total_seconds() / 86400)
        recurring[cat_id] += recur > 0

    rows = []
    for c in cats:
        s = stats[c.id]
        ages = open_by_cat[c.id]
        rows.append(
            {
                "slug": c.slug,
                "name": c.name,
                "targets": {"ack_hours": c.ack_hours, "fix_days": c.fix_days},
                "open": len(ages),
                "median_open_age_days": round(median(ages), 1) if ages else None,
                "recurring_open": recurring[c.id],
                "acknowledged": len(s["ack"]),
                "acknowledged_on_time": sum(h <= c.ack_hours for h in s["ack"]),
                "median_ack_hours": round(median(s["ack"]), 1) if s["ack"] else None,
                "fixes_verified": len(s["fix_days"]),
                "median_days_to_verified_fix": (
                    round(median(s["fix_days"]), 1) if s["fix_days"] else None
                ),
                "durability_tested": s["tested"],
                "durability_held": s["held"],
            }
        )
    synthetic = db.scalar(
        select(func.avg(cast(cast(Issue.synthetic, Integer), Float))).where(public)
    )
    return {
        "generated_at": now,
        "window_days": WINDOW_DAYS,
        "durability_after_days": DURABILITY_AFTER_DAYS,
        "categories": rows,
        "synthetic_share": round(float(synthetic or 0), 3),
        "simulated_targets": True,
    }


# ---- open data --------------------------------------------------------------------------

FIELDS = (
    "ref",
    "category",
    "status",
    "lat",
    "lng",
    "approximate_location",
    "reports",
    "recurrences",
    "created_at",
    "last_observed_at",
    "resolved_at",
    "synthetic",
)


def _rows(db: Session) -> list[dict[str, Any]]:
    q = (
        select(
            Issue,
            Category.slug,
            Category.privacy_sensitive,
            func.ST_Y(Issue.public_point).label("lat"),
            func.ST_X(Issue.public_point).label("lng"),
        )
        .join(Category, Category.id == Issue.category_id)
        .where(visible_issues(None))
        .order_by(Issue.id)
        .limit(OPEN_DATA_LIMIT)
    )
    out = []
    for issue, slug, sensitive, lat, lng in db.execute(q).all():
        out.append(
            {
                "ref": issue.ref,
                "category": slug,
                "status": issue.status.value,
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "approximate_location": bool(sensitive),
                "reports": issue.report_count,
                "recurrences": issue.recurrence_count,
                "created_at": issue.created_at.isoformat(),
                "last_observed_at": issue.last_observed_at.isoformat(),
                "resolved_at": issue.resolved_at.isoformat() if issue.resolved_at else None,
                "synthetic": issue.synthetic,
            }
        )
    return out


def issues_csv(db: Session) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    for r in _rows(db):
        w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    return buf.getvalue()


def issues_geojson(db: Session) -> str:
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r["lng"], r["lat"]]},
            "properties": {k: v for k, v in r.items() if k not in ("lat", "lng")},
        }
        for r in _rows(db)
    ]
    return json.dumps(
        {
            "type": "FeatureCollection",
            "license": LICENSE,
            "attribution": "Urban Echo (student prototype). Synthetic rows are demo data.",
            "features": features,
        },
        separators=(",", ":"),
    )
