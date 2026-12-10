"""Neighbourhood Pulse (U11): public, aggregate signals about how an area is doing.

Everything here is computed from public, non-rejected issues only, and is safe to show
to anyone: no reporter appears, and map hotspots are suppressed below a minimum count
so a single household's reports cannot be singled out.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import Float, Integer, and_, case, cast, distinct, func, select
from sqlalchemy.orm import Session

from urban_echo.geo.models import Area
from urban_echo.insights.schemas import (
    ActivityItem,
    CategoryPulse,
    Durability,
    Hotspot,
    PulseArea,
    PulseCounts,
    PulseOut,
    WeekPoint,
)
from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueEvent
from urban_echo.issues.service import visible_issues
from urban_echo.reports.models import ModerationState, Report
from urban_echo.taxonomy.models import Category

HOTSPOT_MIN_ISSUES = 3  # small-cell suppression
HOTSPOT_GRID_DEG = 0.0025  # about 270 m at Nagpur's latitude
WEEKS = 12
DURABILITY_AFTER_DAYS = 30  # a fix must have had this long to fail before it counts

# Public timeline moments worth showing in the city feed, by status-machine action.
FEED_ACTIONS = {
    "confirm": "confirmed",
    "submit_resolution": "resolution_submitted",
    "verify": "verified",
    "reopen": "reopened",
    "close": "closed",
}


def _scope(area_id: int | None) -> Any:
    cond = visible_issues(None)
    if area_id is not None:
        cond = and_(cond, Issue.area_id == area_id)
    return cond


def _median(expr: Any) -> Any:
    return func.percentile_cont(0.5).within_group(expr)


def pulse(db: Session, area_slug: str | None = None) -> PulseOut | None:
    now = datetime.now(UTC)
    area = None
    if area_slug:
        area = db.scalar(select(Area).where(Area.slug == area_slug))
        if area is None:
            return None
    scope = _scope(area.id if area else None)
    open_statuses = list(OPEN_STATUSES)
    days = 86400.0

    issue_row = db.execute(
        select(
            func.count().filter(Issue.status.in_(open_statuses)).label("open"),
            func.count().filter(Issue.created_at >= now - timedelta(days=30)).label("new_30d"),
            func.count()
            .filter(Issue.status.in_(open_statuses), Issue.recurrence_count > 0)
            .label("recurring_open"),
            func.count().label("total"),
            _median(func.extract("epoch", Issue.resolved_at - Issue.created_at) / days)
            .filter(Issue.resolved_at.is_not(None))
            .label("median_fix"),
        ).where(scope)
    ).one()

    counted = and_(Report.moderation_state != ModerationState.REJECTED, scope)
    report_row = db.execute(
        select(
            func.count().label("reports"),
            func.count(distinct(Report.issue_id)).label("issues"),
            func.coalesce(func.avg(cast(cast(Report.synthetic, Integer), Float)), 0.0).label(
                "synthetic"
            ),
        )
        .select_from(Report)
        .join(Issue, Issue.id == Report.issue_id)
        .where(counted)
    ).one()

    # Fix durability and recent verifications, from the append-only timeline.
    action = IssueEvent.data["action"].astext
    verified = (
        select(IssueEvent.issue_id, func.min(IssueEvent.created_at).label("at"))
        .join(Issue, Issue.id == IssueEvent.issue_id)
        .where(IssueEvent.type == "status.changed", action == "verify", scope)
        .group_by(IssueEvent.issue_id)
        .subquery()
    )
    reopened = (
        select(IssueEvent.id)
        .where(
            IssueEvent.issue_id == verified.c.issue_id,
            IssueEvent.type == "status.changed",
            action == "reopen",
            IssueEvent.created_at > verified.c.at,
        )
        .exists()
    )
    mature = verified.c.at <= now - timedelta(days=DURABILITY_AFTER_DAYS)
    dur = db.execute(
        select(
            func.count().filter(mature).label("verified"),
            func.count().filter(mature, ~reopened).label("held"),
            func.count().filter(verified.c.at >= now - timedelta(days=30)).label("recent"),
        ).select_from(verified)
    ).one()

    weekly = _weekly(db, scope, now)

    cat_rows = db.execute(
        select(
            Category.slug,
            func.count().label("open"),
            _median(func.extract("epoch", now - Issue.created_at) / days).label("age"),
        )
        .join(Category, Category.id == Issue.category_id)
        .where(scope, Issue.status.in_(open_statuses))
        .group_by(Category.slug)
        .order_by(func.count().desc(), Category.slug)
    ).all()

    return PulseOut(
        generated_at=now,
        area=PulseArea(slug=area.slug, name=area.name) if area else None,
        counts=PulseCounts(
            open=issue_row.open,
            new_30d=issue_row.new_30d,
            verified_30d=dur.recent,
            recurring_open=issue_row.recurring_open,
            issues_total=issue_row.total,
            reports_total=report_row.reports,
            reports_connected=max(0, report_row.reports - report_row.issues),
        ),
        median_days_to_verified_fix=_round(issue_row.median_fix),
        durability=Durability(
            verified=dur.verified,
            held=dur.held,
            rate=round(dur.held / dur.verified, 3) if dur.verified else None,
        ),
        weekly=weekly,
        categories=[
            CategoryPulse(slug=r.slug, open=r.open, median_age_days=_round(r.age)) for r in cat_rows
        ],
        hotspots=_hotspots(db, scope),
        hotspot_min_issues=HOTSPOT_MIN_ISSUES,
        synthetic_share=round(float(report_row.synthetic), 3),
    )


def _round(value: Any) -> float | None:
    return None if value is None else round(float(value), 1)


def _week(d: datetime) -> date:
    day = d.astimezone(UTC).date()
    return day - timedelta(days=day.weekday())


def _weekly(db: Session, scope: Any, now: datetime) -> list[WeekPoint]:
    first = _week(now) - timedelta(weeks=WEEKS - 1)
    since = datetime(first.year, first.month, first.day, tzinfo=UTC)
    week = func.date_trunc("week", func.timezone("UTC", Report.created_at))
    reported: dict[datetime, int] = dict(
        db.execute(
            select(week, func.count())
            .join(Issue, Issue.id == Report.issue_id)
            .where(scope, Report.created_at >= since)
            .where(Report.moderation_state != ModerationState.REJECTED)
            .group_by(week)
        ).all()
    )
    ev_week = func.date_trunc("week", func.timezone("UTC", IssueEvent.created_at))
    verified: dict[datetime, int] = dict(
        db.execute(
            select(ev_week, func.count())
            .join(Issue, Issue.id == IssueEvent.issue_id)
            .where(
                scope,
                IssueEvent.type == "status.changed",
                IssueEvent.data["action"].astext == "verify",
                IssueEvent.created_at >= since,
            )
            .group_by(ev_week)
        ).all()
    )
    by_date = {
        "reported": {k.date(): v for k, v in reported.items()},
        "verified": {k.date(): v for k, v in verified.items()},
    }
    return [
        WeekPoint(
            week_start=w,
            reported=by_date["reported"].get(w, 0),
            verified=by_date["verified"].get(w, 0),
        )
        for w in (first + timedelta(weeks=i) for i in range(WEEKS))
    ]


def _hotspots(db: Session, scope: Any) -> list[Hotspot]:
    """Open issues counted on a ~270 m grid; cells under the minimum are not returned."""
    gx = func.floor(func.ST_X(Issue.public_point) / HOTSPOT_GRID_DEG)
    gy = func.floor(func.ST_Y(Issue.public_point) / HOTSPOT_GRID_DEG)
    ranked = (
        select(
            gx.label("gx"),
            gy.label("gy"),
            Category.slug.label("slug"),
            func.count().over(partition_by=(gx, gy)).label("n"),
            func.row_number()
            .over(partition_by=(gx, gy, Category.slug), order_by=Issue.id)
            .label("rn"),
            func.count().over(partition_by=(gx, gy, Category.slug)).label("cat_n"),
        )
        .join(Category, Category.id == Issue.category_id)
        .where(scope, Issue.status.in_(list(OPEN_STATUSES)))
        .subquery()
    )
    rows = db.execute(
        select(ranked.c.gx, ranked.c.gy, ranked.c.n, ranked.c.slug, ranked.c.cat_n)
        .where(ranked.c.rn == 1, ranked.c.n >= HOTSPOT_MIN_ISSUES)
        .order_by(ranked.c.n.desc(), ranked.c.cat_n.desc(), ranked.c.slug)
    ).all()
    cells: dict[tuple[int, int], Hotspot] = {}
    for r in rows:
        key = (int(r.gx), int(r.gy))
        if key not in cells:  # rows arrive with each cell's largest category first
            cells[key] = Hotspot(
                lng=round((key[0] + 0.5) * HOTSPOT_GRID_DEG, 5),
                lat=round((key[1] + 0.5) * HOTSPOT_GRID_DEG, 5),
                issues=int(r.n),
                top_category=r.slug,
            )
    return sorted(cells.values(), key=lambda h: -h.issues)[:50]


def activity(db: Session, limit: int = 20) -> list[ActivityItem]:
    """Recent public moments across the city. No people, only what happened to what."""
    action = IssueEvent.data["action"].astext
    kind = case(
        (IssueEvent.type == "issue.created", "reported"),
        (IssueEvent.type == "report.added", "confirmed_by_resident"),
        *((action == a, k) for a, k in FEED_ACTIONS.items()),
        else_=None,
    ).label("kind")
    rows = db.execute(
        select(kind, Issue.id, Issue.title, Category.slug, IssueEvent.created_at)
        .join(Issue, Issue.id == IssueEvent.issue_id)
        .join(Category, Category.id == Issue.category_id)
        .where(visible_issues(None))
        .where(
            (IssueEvent.type == "issue.created")
            # A new issue's first report is the "reported" moment; later ones are news.
            | (
                (IssueEvent.type == "report.added")
                & (IssueEvent.data["observation_type"].astext != "new")
            )
            | ((IssueEvent.type == "status.changed") & action.in_(list(FEED_ACTIONS)))
        )
        .order_by(IssueEvent.created_at.desc(), IssueEvent.id.desc())
        .limit(limit)
    ).all()
    return [
        ActivityItem(
            kind=r.kind,
            issue_id=r.id,
            ref=f"UE-{r.id:05d}",
            title=r.title,
            category_slug=r.slug,
            at=r.created_at,
        )
        for r in rows
    ]
