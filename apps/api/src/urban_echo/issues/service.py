"""Reading issues with privacy-aware visibility, and keeping their derived scores fresh."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, and_, case, exists, func, or_, select
from sqlalchemy.orm import Session

from urban_echo.connect.models import IssueLink
from urban_echo.core.geo import distance_m, within_m
from urban_echo.geo.models import Area, Place
from urban_echo.identity.models import Role, User
from urban_echo.issues import priority as prio
from urban_echo.issues import scoring
from urban_echo.issues.models import (
    OPEN_STATUSES,
    Issue,
    IssueEvent,
    IssueStatus,
    PrioritySnapshot,
    Visibility,
)
from urban_echo.issues.schemas import (
    IssueDetail,
    IssueLinkOut,
    IssueSummary,
    NearbyIssue,
    Point,
    PriorityPart,
    ReportPublic,
    ScorePart,
    TimelineEvent,
)
from urban_echo.lifecycle import state_machine as sm
from urban_echo.lifecycle.models import IssueNote, Resolution
from urban_echo.lifecycle.schemas import ActionOut, NoteOut, ResolutionOut, StaffPermissions
from urban_echo.reports.models import Evidence, ModerationState, ObservationType, Report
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
        priority=issue.priority,
        recurrence_count=issue.recurrence_count,
        synthetic=issue.synthetic,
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
    sort: str = "priority",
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
    order = (
        (Issue.priority.desc(), Issue.updated_at.desc())
        if sort == "priority"
        else (Issue.updated_at.desc(),)
    )
    # The total rides along as a window column, saving a separate COUNT round trip.
    rows = db.execute(
        query.add_columns(func.count().over().label("total_count"))
        .order_by(*order, Issue.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    if rows:
        total = int(rows[0].total_count)
    else:
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0 if offset else 0
    return [_summary(r) for r in rows], total


def nearby(
    db: Session,
    user: User | None,
    lat: float,
    lng: float,
    category_id: int | None,
    description: str | None = None,
) -> list[NearbyIssue]:
    """Match-first discovery (U1) ranked by the explainable matching engine (U5)."""
    from urban_echo.connect import service as connect  # noqa: PLC0415 (import cycle)

    found = connect.find_candidates(
        db, user, lat=lat, lng=lng, category_id=category_id, description=description
    )
    return [connect.to_nearby(c, category_id) for c in found]


def evidence_out(e: Evidence) -> EvidenceOut:
    return EvidenceOut(
        id=e.id,
        url=f"/api/v1/media/{e.id}",
        width=e.width,
        height=e.height,
        provenance=e.provenance,
    )


def get_detail(db: Session, user: User | None, issue_id: int) -> IssueDetail | None:
    from urban_echo.engage import service as engage  # noqa: PLC0415 (import cycle)

    row = db.execute(
        _summary_query()
        .add_columns(Area.name.label("area_name"))
        .outerjoin(Area, Area.id == Issue.area_id)
        .where(Issue.id == issue_id)
        .where(visible_issues(user))
    ).first()
    if row is None:
        return None
    issue: Issue = row[0]
    if (
        issue.status == IssueStatus.WATCHING
        and issue.watch_until is not None
        and issue.watch_until <= datetime.now(UTC)
    ):
        from urban_echo.lifecycle import service as lifecycle  # noqa: PLC0415 (import cycle)

        lifecycle.sweep(db)
        db.refresh(issue)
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
                synthetic=r.synthetic,
                photos=[evidence_out(e) for e in photos.get(r.id, [])],
            )
        )
    events = db.scalars(
        select(IssueEvent)
        .where(IssueEvent.issue_id == issue.id)
        .order_by(IssueEvent.created_at, IssueEvent.id)
    )
    explain = issue.explain or explain_of(_scores(db, issue))
    following, followers = engage.follow_state(db, user.id if user else None, issue.id)
    detail: IssueDetail = _summary(
        row,
        IssueDetail,
        area_name=row.area_name,
        hazard_flags=issue.hazard_flags,
        severity_parts=[ScorePart(**p) for p in explain["severity"]],
        confidence_parts=[ScorePart(**p) for p in explain["confidence"]],
        priority_parts=[PriorityPart(**p) for p in explain["priority"]],
        priority_hints=explain["hints"],
        links=_links(db, user, issue.id),
        watch_until=issue.watch_until,
        resolution=_resolution(db, user, issue.id),
        notes=_notes(db, user, issue.id),
        permissions=_permissions(user, issue),
        following=following,
        followers=followers,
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


def _resolution(db: Session, user: User | None, issue_id: int) -> ResolutionOut | None:
    res = db.scalar(
        select(Resolution)
        .where(Resolution.issue_id == issue_id)
        .order_by(Resolution.id.desc())
        .limit(1)
    )
    if res is None:
        return None
    photos = db.scalars(
        select(Evidence).where(Evidence.resolution_id == res.id, Evidence.hidden.is_(False))
    )
    confirmations = (
        db.scalar(
            select(func.count(func.distinct(Report.reporter_id))).where(
                Report.issue_id == issue_id,
                Report.observation_type == ObservationType.LOOKS_FIXED,
                Report.created_at >= res.created_at,
                Report.reporter_id != res.submitted_by,
                Report.moderation_state != ModerationState.REJECTED,
            )
        )
        or 0
    )
    return ResolutionOut(
        id=res.id,
        note=res.note,
        submitted_at=res.created_at,
        challenge_until=res.challenge_until,
        outcome=res.outcome,
        decided_at=res.decided_at,
        decision_reason=res.decision_reason,
        confirmations=confirmations,
        submitted_by_me=user is not None and user.id == res.submitted_by,
        photos=[evidence_out(e) for e in photos],
    )


def _notes(db: Session, user: User | None, issue_id: int) -> list[NoteOut]:
    staff = is_staff(user)
    out = []
    for n in db.scalars(
        select(IssueNote).where(IssueNote.issue_id == issue_id).order_by(IssueNote.created_at)
    ):
        mine = user is not None and n.author_id == user.id
        if n.moderation_state in ("held", "rejected") and not (staff or mine):
            continue
        out.append(
            NoteOut(
                id=n.id,
                kind=n.kind,
                text=n.text,
                since=n.since,
                moderation_state=n.moderation_state,
                is_mine=mine,
                created_at=n.created_at,
            )
        )
    return out


def _permissions(user: User | None, issue: Issue) -> StaffPermissions:
    if user is None:
        return StaffPermissions(
            actions=[],
            can_submit_resolution=False,
            can_decide_resolution=False,
            can_edit_title=False,
        )
    submit = sm.BY_NAME["submit_resolution"]
    verify = sm.BY_NAME["verify"]
    return StaffPermissions(
        actions=[
            ActionOut(name=t.name, reason_required=t.reason_required)
            for t in sm.available(issue, user)
        ],
        can_submit_resolution=issue.status in submit.sources and sm.can_act(submit, user),
        can_decide_resolution=issue.status in verify.sources and sm.can_act(verify, user),
        can_edit_title=user.role in (Role.MODERATOR, Role.ADMIN),
    )


def _links(db: Session, user: User | None, issue_id: int) -> list[IssueLinkOut]:
    """Both directions in one round trip: join the issue on the far end of each link."""
    other_id = case(
        (IssueLink.from_issue_id == issue_id, IssueLink.to_issue_id),
        else_=IssueLink.from_issue_id,
    )
    rows = db.execute(
        select(IssueLink, Issue)
        .join(Issue, Issue.id == other_id)
        .where(or_(IssueLink.from_issue_id == issue_id, IssueLink.to_issue_id == issue_id))
        .where(visible_issues(user))
        .order_by(IssueLink.from_issue_id != issue_id, IssueLink.created_at)
    ).all()
    return [
        IssueLinkOut(
            type=link.type,
            direction="from" if link.from_issue_id == issue_id else "to",
            issue_id=o.id,
            ref=o.ref,
            title=o.title,
            status=o.status.value,
            reason=link.reason,
            created_at=link.created_at,
        )
        for link, o in rows
    ]


@dataclass
class Scores:
    severity: int
    confidence: int
    report_count: int
    priority: int
    hazard_flags: list[str]
    severity_parts: list[scoring.Part]
    confidence_parts: list[scoring.Part]
    priority_parts: list[prio.Component]
    hints: list[str]


def explain_of(sc: Scores) -> dict[str, Any]:
    return {
        "severity": [p.as_dict() for p in sc.severity_parts],
        "confidence": [p.as_dict() for p in sc.confidence_parts],
        "priority": [p.as_dict() for p in sc.priority_parts],
        "hints": sc.hints,
    }


def explanation(db: Session, issue: Issue) -> dict[str, Any]:
    return explain_of(_scores(db, issue))


def point_of(issue: Issue) -> Any:
    """The issue's stored point as SQL (the loaded attribute is raw WKB, not a geometry)."""
    return select(Issue.precise_point).where(Issue.id == issue.id).scalar_subquery()


def _active_reporters(db: Session, issue: Issue) -> int:
    """Distinct residents reporting in this issue's area in the last 90 days."""
    since = datetime.now(UTC) - timedelta(days=90)
    query = (
        select(func.count(func.distinct(Report.reporter_id)))
        .join(Issue, Issue.id == Report.issue_id)
        .where(Report.created_at >= since)
    )
    if issue.area_id is not None:
        query = query.where(Issue.area_id == issue.area_id)
    else:
        query = query.where(within_m(Report.precise_point, point_of(issue), 1000.0))
    return db.scalar(query) or 0


def _places_near(db: Session, issue: Issue) -> list[tuple[str, str, float]]:
    dist = distance_m(Place.point, point_of(issue))
    rows = db.execute(
        select(Place.kind, Place.name, dist.label("d")).where(
            within_m(Place.point, point_of(issue), prio.PLACE_RADIUS_M)
        )
    ).all()
    return [(r.kind, r.name, float(r.d)) for r in rows]


def _scores(db: Session, issue: Issue) -> Scores:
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
    plausible = sum(scoring.photo_is_plausible(e.provenance) for e in evidence)
    reporters = len({r.reporter_id for r in reports})
    conf, conf_parts = scoring.confidence(
        reporters=reporters,
        longest_description=max((len(r.description) for r in reports), default=0),
        photos=len(evidence),
        plausible_photos=plausible,
        moderator_confirmed=issue.status in REVIEWED,
    )
    created = issue.created_at or datetime.now(UTC)
    end = issue.resolved_at or datetime.now(UTC)
    total, parts = prio.compute(
        severity=sev,
        confidence=conf,
        reporters=reporters,
        active_reporters_in_area=_active_reporters(db, issue),
        days_open=(end - created).total_seconds() / 86400,
        places=_places_near(db, issue),
        recurrences=issue.recurrence_count,
    )
    return Scores(
        severity=sev,
        confidence=conf,
        report_count=len(reports),
        priority=total,
        hazard_flags=flags,
        severity_parts=sev_parts,
        confidence_parts=conf_parts,
        priority_parts=parts,
        hints=prio.hints(parts, has_photo=bool(evidence), has_plausible_photo=plausible > 0),
    )


def refresh(db: Session, issue: Issue) -> None:
    """Recompute cached fields from the source-of-truth rows (call before commit).

    A PrioritySnapshot is written whenever the priority or any component changes, so
    the explanation shown at any past moment can be reconstructed.
    """
    db.flush()
    sc = _scores(db, issue)
    issue.hazard_flags = sc.hazard_flags
    issue.severity, issue.confidence, issue.report_count = (
        sc.severity,
        sc.confidence,
        sc.report_count,
    )
    components = [p.as_dict() for p in sc.priority_parts]
    last = db.scalar(
        select(PrioritySnapshot)
        .where(PrioritySnapshot.issue_id == issue.id)
        .order_by(PrioritySnapshot.id.desc())
        .limit(1)
    )
    if last is None or last.total != sc.priority or last.components != components:
        db.add(
            PrioritySnapshot(
                issue_id=issue.id,
                total=sc.priority,
                weights_version=prio.WEIGHTS_VERSION,
                components=components,
            )
        )
    issue.priority = sc.priority
    issue.explain = explain_of(sc)
    issue.updated_at = func.now()
