"""Finding candidate issues for a new report, logging the decision, and typed links."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from urban_echo.connect import matching
from urban_echo.connect.models import IssueLink, MatchCandidate
from urban_echo.core.geo import distance_m, make_point, within_m
from urban_echo.identity.models import User
from urban_echo.issues import service as issues
from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueEvent, IssueStatus, Visibility
from urban_echo.issues.schemas import MatchReason, NearbyIssue
from urban_echo.reports.models import ModerationState, Report
from urban_echo.taxonomy.models import Category

MAX_CANDIDATES = 6
RESOLVED = (IssueStatus.VERIFIED_RESOLVED, IssueStatus.WATCHING, IssueStatus.CLOSED)


@dataclass
class Candidate:
    row: Any
    distance_m: float
    scored: matching.Scored

    @property
    def issue(self) -> Issue:
        issue: Issue = self.row[0]
        return issue


def find_candidates(
    db: Session,
    user: User | None,
    *,
    lat: float,
    lng: float,
    category_id: int | None,
    description: str | None = None,
    include_issue_id: int | None = None,
) -> list[Candidate]:
    """Score open issues near a pin. include_issue_id is always scored (for logging)."""
    category = db.get(Category, category_id) if category_id is not None else None
    radius = matching.search_radius_m(category.match_radius_m if category else 30)
    here = make_point(lat, lng)
    dist = distance_m(Issue.precise_point, here)
    near = within_m(Issue.precise_point, here, radius)
    days = func.extract("epoch", func.now() - Issue.last_observed_at) / 86400.0
    query = (
        issues._summary_query()
        .add_columns(
            dist.label("distance"),
            days.label("days"),
            Category.match_radius_m,
            Category.recurrence_window_days,
        )
        .where(issues.visible_issues(user))
        .where(Issue.status.in_(OPEN_STATUSES | {IssueStatus.WATCHING}))
        .where(or_(near, Issue.id == include_issue_id) if include_issue_id else near)
    )
    rows = db.execute(query).all()
    if not rows:
        return []

    sims: dict[int, float] = {}
    texts: dict[int, list[str]] = {}
    q = (description or "").strip()
    if q:
        public_reports = (
            Report.issue_id.in_([r[0].id for r in rows]),
            Report.visibility == Visibility.PUBLIC,
            Report.moderation_state.notin_([ModerationState.HELD, ModerationState.REJECTED]),
        )
        for issue_id, sim in db.execute(
            select(Report.issue_id, func.max(func.similarity(Report.description, q)))
            .where(*public_reports)
            .group_by(Report.issue_id)
        ):
            sims[issue_id] = float(sim or 0.0)
        for issue_id, text in db.execute(
            select(Report.issue_id, Report.description).where(*public_reports)
        ):
            texts.setdefault(issue_id, []).append(text)

    out = []
    for r in rows:
        issue: Issue = r[0]
        # The issue's own radius decides "same spot" (a lamp is a point, a dump is an area).
        own_radius = max(r.match_radius_m, category.match_radius_m if category else 0)
        relation_score = matching.category_score(category.slug, r.slug) if category else 0.5
        s = matching.combine(
            matching.distance_score(r.distance, own_radius),
            relation_score,
            matching.text_score(sims.get(issue.id, 0.0)) if q else None,
            matching.time_score(r.days, r.recurrence_window_days),
        )
        relation = (
            "same" if relation_score == 1.0 else "related" if relation_score > 0 else "different"
        )
        s.reasons = matching.reasons(
            s,
            distance_m=r.distance,
            category_relation=relation if category else "different",
            shared=matching.shared_words(q, texts.get(issue.id, [])) if q else [],
            days=r.days,
        )
        out.append(Candidate(r, r.distance, s))
    out.sort(key=lambda c: (-c.scored.total, c.distance_m))
    top = out[:MAX_CANDIDATES]
    if include_issue_id and all(c.issue.id != include_issue_id for c in top):
        top += [c for c in out if c.issue.id == include_issue_id]
    return top


def to_nearby(c: Candidate, category_id: int | None) -> NearbyIssue:
    out: NearbyIssue = issues._summary(
        c.row,
        NearbyIssue,
        distance_m=round(c.distance_m),
        same_category=category_id is not None and c.issue.category_id == category_id,
        match_score=round(c.scored.total * 100),
        match_band=c.scored.band,
        match_reasons=[MatchReason(**r) for r in c.scored.reasons],
    )
    return out


def log_decision(
    db: Session, report: Report, candidates: list[Candidate], chosen_issue_id: int | None
) -> None:
    """Store every candidate with its signals and whether the reporter chose it."""
    for rank, c in enumerate(candidates):
        s = c.scored
        db.add(
            MatchCandidate(
                report_id=report.id,
                issue_id=c.issue.id,
                rank=rank,
                distance_m=round(c.distance_m, 1),
                distance_score=s.distance,
                category_score=s.category,
                text_score=s.text,
                time_score=s.time,
                total=s.total,
                band=s.band,
                weights_version=matching.WEIGHTS_VERSION,
                decision="accepted" if c.issue.id == chosen_issue_id else "rejected",
            )
        )


def detect_recurrence(db: Session, issue: Issue, category: Category) -> Issue | None:
    """A new issue where the same problem was fixed recently is a recurrence (report 9.4).

    It is linked, never merged: the fixed issue keeps its history and the fix durability
    statistics can count how often fixes did not hold.
    """
    since = datetime.now(UTC) - timedelta(days=category.recurrence_window_days)
    radius = max(30.0, category.match_radius_m * 1.5)
    previous = db.scalar(
        select(Issue)
        .where(Issue.id != issue.id)
        .where(Issue.category_id == category.id)
        .where(Issue.status.in_(RESOLVED))
        .where(Issue.resolved_at >= since)
        .where(within_m(Issue.precise_point, issues.point_of(issue), radius))
        .order_by(Issue.resolved_at.desc())
        .limit(1)
    )
    if previous is None:
        return None
    issue.recurrence_count = previous.recurrence_count + 1
    db.add(
        IssueLink(
            from_issue_id=issue.id,
            to_issue_id=previous.id,
            type="recurrence",
            reason="Same category reported at the same spot after a verified fix.",
            data={"times": issue.recurrence_count},
        )
    )
    for target, other in ((issue, previous), (previous, issue)):
        db.add(
            IssueEvent(
                issue_id=target.id,
                type="link.recurrence",
                data={"issue_id": other.id, "ref": other.ref, "times": issue.recurrence_count},
            )
        )
    return previous


class LinkError(ValueError):
    pass


def create_link(
    db: Session, actor: User, from_id: int, to_id: int, link_type: str, reason: str
) -> IssueLink:
    """Staff link two issues. Duplicates stay visible and point to the canonical issue."""
    if from_id == to_id:
        raise LinkError("An issue cannot be linked to itself.")
    a, b = db.get(Issue, from_id), db.get(Issue, to_id)
    if a is None or b is None:
        raise LookupError("Issue not found.")
    exists = db.scalar(
        select(IssueLink.id).where(
            IssueLink.from_issue_id == from_id,
            IssueLink.to_issue_id == to_id,
            IssueLink.type == link_type,
        )
    )
    if exists:
        raise LinkError("These issues are already linked this way.")
    if link_type == "duplicate" and db.scalar(
        select(IssueLink.id).where(
            IssueLink.from_issue_id == to_id,
            IssueLink.to_issue_id == from_id,
            IssueLink.type == "duplicate",
        )
    ):
        raise LinkError("The other issue is already marked as a duplicate of this one.")
    link = IssueLink(
        from_issue_id=from_id, to_issue_id=to_id, type=link_type, created_by=actor.id, reason=reason
    )
    db.add(link)
    for target, other in ((a, b), (b, a)):
        db.add(
            IssueEvent(
                issue_id=target.id,
                actor_id=actor.id,
                actor_role=actor.role.value,
                type=f"link.{link_type}",
                reason=reason,
                data={
                    "issue_id": other.id,
                    "ref": other.ref,
                    "direction": "from" if target is a else "to",
                },
            )
        )
    return link
