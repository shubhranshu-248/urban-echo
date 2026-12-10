"""Reading issues with privacy-aware visibility, and keeping their derived scores fresh."""

from typing import Any

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.orm import Session

from urban_echo.core.geo import distance_m, make_point, within_m
from urban_echo.geo.models import Area
from urban_echo.identity.models import Role, User
from urban_echo.issues import scoring
from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueEvent, IssueStatus, Visibility
from urban_echo.issues.schemas import (
    IssueDetail,
    IssueSummary,
    NearbyIssue,
    Point,
    ReportPublic,
    ScorePart,
    TimelineEvent,
)
from urban_echo.reports.models import Evidence, ModerationState, Report
from urban_echo.reports.schemas import EvidenceOut
from urban_echo.taxonomy.models import Category

REVIEWED = {
    IssueStatus.CONFIRMED,
    IssueStatus.ACKNOWLEDGED,
    IssueStatus.ASSIGNED,
    IssueStatus.IN_PROGRESS,
    IssueStatus.RESOLUTION_SUBMITTED,
    IssueStatus.VERIFIED_RESOLVED,
    IssueStatus.WATCHING,
    IssueStatus.CLOSED,
}
PARTNER = {
    IssueStatus.ACKNOWLEDGED,
    IssueStatus.ASSIGNED,
    IssueStatus.IN_PROGRESS,
    IssueStatus.RESOLUTION_SUBMITTED,
    IssueStatus.VERIFIED_RESOLVED,
    IssueStatus.WATCHING,
    IssueStatus.CLOSED,
}
VERIFIED = {IssueStatus.VERIFIED_RESOLVED, IssueStatus.WATCHING, IssueStatus.CLOSED}
STATUS_GROUPS: dict[str, set[IssueStatus]] = {
    "open": set(OPEN_STATUSES),
    "resolved": set(VERIFIED),
    "all": set(IssueStatus) - {IssueStatus.REJECTED},
}


def is_staff(user: User | None) -> bool:
    return user is not None and user.role != Role.RESIDENT


def evidence_levels(status: IssueStatus) -> list[str]:
    """Report 8.1: separate labels, never conflated."""
    levels = ["reported", "platform_checked"]
    if status in REVIEWED:
        levels.append("moderator_reviewed")
    if status in PARTNER:
        levels.append("partner_acknowledged")
    if status in VERIFIED:
        levels.append("resolution_verified")
    return levels


def visible_issues(user: User | None) -> Any:
    """SQL condition: which issues this viewer may see."""
    if is_staff(user):
        return Issue.status != IssueStatus.REJECTED
    public = and_(Issue.visibility == Visibility.PUBLIC, Issue.status != IssueStatus.REJECTED)
    if user is None:
        return public
    mine = exists().where(Report.issue_id == Issue.id, Report.reporter_id == user.id)
    return or_(public, and_(Issue.visibility == Visibility.LIMITED, mine))


def _summary_query() -> Select[Any]:
    return select(
        Issue,
        func.ST_Y(Issue.public_point).label("lat"),
        func.ST_X(Issue.public_point).label("lng"),
        Category.slug,
        Category.privacy_sensitive,
    ).join(Category, Category.id == Issue.category_id)


def _summary(row: Any, cls: type[IssueSummary] = IssueSummary, **extra: Any) -> Any:
    issue: Issue = row[0]
    return cls(
        id=issue.id,
        ref=issue.ref,
        title=issue.title,
        category_id=issue.category_id,
        category_slug=row.slug,
        status=issue.status.value,
        visibility=issue.visibility.value,
        point=Point(lat=round(row.lat, 6), lng=round(row.lng, 6)),
        approximate_location=bool(row.privacy_sensitive),
        report_count=issue.report_count,
        severity=issue.severity,
        confidence=issue.confidence,
        evidence_levels=evidence_levels(issue.status),
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        last_observed_at=issue.last_observed_at,
        **extra,
    )


def list_issues(
    db: Session,
    user: User | None,
    *,
    bbox: tuple[float, float, float, float] | None,
    categories: list[str],
    status_group: str,
    q: str | None,
    limit: int,
    offset: int,
) -> tuple[list[IssueSummary], int]:
    query = _summary_query().where(visible_issues(user))
    query = query.where(Issue.status.in_(STATUS_GROUPS.get(status_group, STATUS_GROUPS["open"])))
    if bbox:
        query = query.where(
            func.ST_Intersects(Issue.public_point, func.ST_MakeEnvelope(*bbox, 4326))
        )
    if categories:
        query = query.where(Category.slug.in_(categories))
    if q:
        query = query.where(Issue.title.ilike(f"%{q.strip()[:80]}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(query.order_by(Issue.updated_at.desc()).limit(limit).offset(offset)).all()
    return [_summary(r) for r in rows], total


def nearby(
    db: Session, user: User | None, lat: float, lng: float, category_id: int | None
) -> list[NearbyIssue]:
    """Match-first discovery (upgrade U1): open issues close to a pin, nearest first.

    Milestone 3 replaces this ordering with the explainable multi-signal score.
    """
    radius = 150.0
    if category_id is not None:
        cat_radius = db.scalar(select(Category.match_radius_m).where(Category.id == category_id))
        if cat_radius:
            radius = max(radius, cat_radius * 3.0)
    here = make_point(lat, lng)
    dist = distance_m(Issue.precise_point, here)
    rows = db.execute(
        _summary_query()
        .add_columns(dist.label("distance"))
        .where(visible_issues(user))
        .where(Issue.status.in_(OPEN_STATUSES))
        .where(within_m(Issue.precise_point, here, radius))
        .order_by(dist)
        .limit(6)
    ).all()
    return [
        _summary(
            r,
            NearbyIssue,
            distance_m=round(r.distance),
            same_category=category_id is not None and r[0].category_id == category_id,
        )
        for r in rows
    ]


def evidence_out(e: Evidence) -> EvidenceOut:
    return EvidenceOut(
        id=e.id,
        url=f"/api/v1/media/{e.id}",
        width=e.width,
        height=e.height,
        provenance=e.provenance,
    )


def get_detail(db: Session, user: User | None, issue_id: int) -> IssueDetail | None:
    row = db.execute(
        _summary_query().where(Issue.id == issue_id).where(visible_issues(user))
    ).first()
    if row is None:
        return None
    issue: Issue = row[0]
    staff = is_staff(user)
    reports = list(
        db.scalars(select(Report).where(Report.issue_id == issue.id).order_by(Report.created_at))
    )
    photos: dict[int, list[Evidence]] = {}
    for e in db.scalars(
        select(Evidence).where(
            Evidence.report_id.in_([r.id for r in reports]), Evidence.hidden.is_(False)
        )
    ):
        if e.report_id is not None:
            photos.setdefault(e.report_id, []).append(e)
    out_reports = []
    for r in reports:
        mine = user is not None and r.reporter_id == user.id
        if r.moderation_state == ModerationState.REJECTED and not (staff or mine):
            continue
        public_ok = r.visibility == Visibility.PUBLIC and r.moderation_state != ModerationState.HELD
        if not (public_ok or staff or mine):
            continue
        out_reports.append(
            ReportPublic(
                id=r.id,
                observation_type=r.observation_type.value,
                description=r.description,
                moderation_state=r.moderation_state.value,
                created_at=r.created_at,
                is_mine=mine,
                photos=[evidence_out(e) for e in photos.get(r.id, [])],
            )
        )
    events = db.scalars(
        select(IssueEvent).where(IssueEvent.issue_id == issue.id).order_by(IssueEvent.created_at)
    )
    area_name = (
        db.scalar(select(Area.name).where(Area.id == issue.area_id)) if issue.area_id else None
    )
    _, sev_parts, conf_parts = _scores(db, issue)
    detail: IssueDetail = _summary(
        row,
        IssueDetail,
        area_name=area_name,
        hazard_flags=issue.hazard_flags,
        severity_parts=[ScorePart(**p.as_dict()) for p in sev_parts],
        confidence_parts=[ScorePart(**p.as_dict()) for p in conf_parts],
        reports=out_reports,
        timeline=[
            TimelineEvent(
                type=e.type,
                actor_role=e.actor_role,
                from_status=e.from_status,
                to_status=e.to_status,
                reason=e.reason,
                data=e.data,
                created_at=e.created_at,
            )
            for e in events
        ],
    )
    return detail


def _scores(
    db: Session, issue: Issue
) -> tuple[tuple[int, int, int], list[scoring.Part], list[scoring.Part]]:
    category = db.get(Category, issue.category_id)
    if category is None:
        raise LookupError(f"Issue {issue.id} has no category")
    counted = select(Report).where(
        Report.issue_id == issue.id, Report.moderation_state != ModerationState.REJECTED
    )
    reports = list(db.scalars(counted))
    evidence = list(
        db.scalars(
            select(Evidence).where(
                Evidence.report_id.in_([r.id for r in reports]), Evidence.hidden.is_(False)
            )
        )
    )
    flags = sorted({f for r in reports for f in r.hazard_flags})
    sev, sev_parts = scoring.severity(category.base_severity, category.hazard_flags, flags)
    conf, conf_parts = scoring.confidence(
        reporters=len({r.reporter_id for r in reports}),
        longest_description=max((len(r.description) for r in reports), default=0),
        photos=len(evidence),
        plausible_photos=sum(scoring.photo_is_plausible(e.provenance) for e in evidence),
        moderator_confirmed=issue.status in REVIEWED,
    )
    return (sev, conf, len(reports)), sev_parts, conf_parts


def refresh(db: Session, issue: Issue) -> None:
    """Recompute cached fields from the source-of-truth rows (call before commit)."""
    db.flush()
    (sev, conf, count), _, _ = _scores(db, issue)
    reports = select(Report).where(
        Report.issue_id == issue.id, Report.moderation_state != ModerationState.REJECTED
    )
    issue.hazard_flags = sorted({f for r in db.scalars(reports) for f in r.hazard_flags})
    issue.severity, issue.confidence, issue.report_count = sev, conf, count
    issue.updated_at = func.now()
