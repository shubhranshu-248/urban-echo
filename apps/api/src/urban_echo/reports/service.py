"""Creating reports and accepting evidence. The rules here are the heart of 'Observe'."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from urban_echo.connect import service as connect
from urban_echo.core import pii
from urban_echo.core.config import get_settings
from urban_echo.core.geo import distance_m, make_point, snap_point
from urban_echo.core.storage import get_storage
from urban_echo.engage import service as engage
from urban_echo.geo.models import Area
from urban_echo.identity.models import User
from urban_echo.issues import service as issues
from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueEvent, IssueStatus, Visibility
from urban_echo.lifecycle import service as lifecycle
from urban_echo.lifecycle.models import Resolution
from urban_echo.reports import imaging
from urban_echo.reports.models import Evidence, ModerationState, ObservationType, Report
from urban_echo.reports.schemas import ReportCreateIn
from urban_echo.taxonomy.models import Category

# Issues a new observation can join: open ones, and fixed ones still being watched
# (a "still there" report then reopens them).
LINKABLE = OPEN_STATUSES | {IssueStatus.WATCHING}


class ReportRejectedError(ValueError):
    """A business rule refused the report; the message is safe to show the user."""


@dataclass
class CreateResult:
    report: Report
    issue: Issue
    created_issue: bool


def _in_service_area(lat: float, lng: float) -> bool:
    min_lng, min_lat, max_lng, max_lat = get_settings().bbox
    return min_lng <= lng <= max_lng and min_lat <= lat <= max_lat


def create_report(
    db: Session, user: User, body: ReportCreateIn, *, synthetic: bool = False
) -> CreateResult:
    existing = db.scalar(
        select(Report).where(
            Report.reporter_id == user.id, Report.idempotency_key == body.idempotency_key
        )
    )
    if existing is not None:  # a retry of a request that already succeeded
        issue = db.get(Issue, existing.issue_id)
        if issue is None:
            raise LookupError("Report without issue")
        return CreateResult(existing, issue, created_issue=False)

    category = db.get(Category, body.category_id)
    if category is None or not category.is_active:
        raise ReportRejectedError("Please choose a valid category.")
    if not _in_service_area(body.lat, body.lng):
        raise ReportRejectedError("This pin is outside the area Urban Echo currently covers.")
    valid_flags = {h["key"] for h in category.hazard_flags}
    flags = sorted(set(body.hazard_flags) & valid_flags)
    if body.observation_type != ObservationType.NEW and body.issue_id is None:
        raise ReportRejectedError("Choose the issue you are confirming.")

    point = make_point(body.lat, body.lng)
    pii_flags = pii.screen(body.description)
    held = bool(pii_flags)

    evidence = _claim_evidence(db, user, body.evidence_ids)
    # Score candidates with the final inputs, so the logged decision is reproducible.
    candidates = connect.find_candidates(
        db,
        user,
        lat=body.lat,
        lng=body.lng,
        category_id=category.id,
        description=body.description,
        include_issue_id=body.issue_id,
    )

    created_issue = False
    if body.issue_id is not None:
        issue = _linkable_issue(db, user, body, category)
    else:
        area_id, area_name = _area_for(db, point)
        public_point = snap_point(point) if category.privacy_sensitive else point
        issue = Issue(
            title=_auto_title(category.name, area_name),
            category_id=category.id,
            area_id=area_id,
            precise_point=point,
            public_point=public_point,
            visibility=Visibility.LIMITED if held else Visibility.PUBLIC,
            status=IssueStatus.SUBMITTED,
            synthetic=synthetic,
        )
        db.add(issue)
        db.flush()
        created_issue = True
        db.add(
            IssueEvent(
                issue_id=issue.id,
                actor_id=user.id,
                actor_role=user.role.value,
                type="issue.created",
                to_status=IssueStatus.SUBMITTED.value,
            )
        )
        connect.detect_recurrence(db, issue, category)

    report = Report(
        issue_id=issue.id,
        reporter_id=user.id,
        category_id=category.id,
        observation_type=body.observation_type,
        description=body.description,
        precise_point=point,
        hazard_flags=flags,
        visibility=Visibility.LIMITED if held else Visibility.PUBLIC,
        moderation_state=ModerationState.HELD if held else ModerationState.UNREVIEWED,
        pii_flags=pii_flags,
        idempotency_key=body.idempotency_key,
        link_reason={} if created_issue else _link_reason(body, candidates, issue.id),
        synthetic=synthetic,
    )
    db.add(report)
    try:
        db.flush()
    except IntegrityError:
        # Two identical retries raced; the other one won. Return its result.
        db.rollback()
        return create_report(db, user, body)
    for e in evidence:
        e.report_id = report.id
    connect.log_decision(db, report, candidates, None if created_issue else issue.id)
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_id=user.id,
            actor_role=user.role.value,
            type="report.added",
            data={
                "report_id": report.id,
                "observation_type": body.observation_type.value,
                "photos": len(evidence),
            },
        )
    )
    if held:
        db.add(
            IssueEvent(
                issue_id=issue.id,
                type="report.held",
                reason="Possible personal information; waiting for a moderator.",
                data={"report_id": report.id, "kinds": pii_flags},
            )
        )
    if not created_issue:
        lifecycle.on_observation(db, issue, report)
    # Reporters follow what they report; followers and nearby watchers hear about it.
    if not synthetic:
        engage.follow(db, user.id, issue.id)
        if created_issue:
            engage.notify_zones(db, issue, user.id)
            from urban_echo.webhooks import service as webhooks  # noqa: PLC0415

            webhooks.emit(db, issue, "issue.created")
        elif not held:
            engage.notify_followers(
                db, issue, "new_observation", user.id, {"observation": body.observation_type.value}
            )
    issue.last_observed_at = func.now()
    issues.refresh(db, issue)
    db.commit()
    db.refresh(issue)
    return CreateResult(report, issue, created_issue)


def _link_reason(
    body: ReportCreateIn, candidates: list[connect.Candidate], issue_id: int
) -> dict[str, Any]:
    """Why this report joined an existing issue: what the reporter saw, and our own score."""
    chosen = next((c for c in candidates if c.issue.id == issue_id), None)
    out: dict[str, Any] = {"shown": body.match_reason or {}}
    if chosen is not None:
        out["score"] = chosen.scored.as_dict()
        out["reasons"] = chosen.scored.reasons
    return out


def _claim_evidence(db: Session, user: User, ids: list[uuid.UUID]) -> list[Evidence]:
    if not ids:
        return []
    found = list(
        db.scalars(
            select(Evidence).where(
                Evidence.id.in_(ids), Evidence.uploader_id == user.id, Evidence.report_id.is_(None)
            )
        )
    )
    if len(found) != len(set(ids)):
        raise ReportRejectedError(
            "One of the photos could not be attached. Please upload it again."
        )
    return found


def _linkable_issue(db: Session, user: User, body: ReportCreateIn, category: Category) -> Issue:
    issue = db.scalar(
        select(Issue).where(Issue.id == body.issue_id).where(issues.visible_issues(user))
    )
    if issue is None or issue.status not in LINKABLE:
        raise ReportRejectedError("That issue is not open for new observations.")
    if issue.category_id != category.id:
        raise ReportRejectedError("Your category differs from that issue's category.")
    limit = max(250.0, category.match_radius_m * 5.0)
    gap = db.scalar(
        select(distance_m(Issue.precise_point, make_point(body.lat, body.lng))).where(
            Issue.id == issue.id
        )
    )
    if gap is None or gap > limit:
        raise ReportRejectedError("Your pin is too far from that issue to be the same problem.")
    return issue


def _area_for(db: Session, point: Any) -> tuple[int | None, str | None]:
    row = db.execute(
        select(Area.id, Area.name).where(func.ST_Contains(Area.boundary, point)).limit(1)
    ).first()
    return (row.id, row.name) if row else (None, None)


def _auto_title(category_name: str, area_name: str | None) -> str:
    """Upgrade U1: residents don't write titles; this one is editable by moderators."""
    place = area_name.split(",")[0] if area_name else "Nagpur"
    return f"{category_name} in {place}"[:140]


def store_evidence(
    db: Session,
    user: User,
    raw: bytes,
    *,
    photo_lat: float | None,
    photo_lng: float | None,
    photo_taken_at: datetime | None,
    pin_lat: float | None,
    pin_lng: float | None,
) -> Evidence:
    """Validate, clean and store a photo. Photo GPS is compared to the pin, then discarded."""
    if len(raw) > get_settings().max_upload_bytes:
        raise ReportRejectedError("Photos must be smaller than 8 MB.")
    try:
        img = imaging.clean(raw)
    except imaging.InvalidImageError as exc:
        raise ReportRejectedError(str(exc)) from exc

    provenance: dict[str, Any] = {"source": "device", "has_gps": photo_lat is not None}
    if None not in (photo_lat, photo_lng, pin_lat, pin_lng):
        gap = db.scalar(
            select(distance_m(make_point(photo_lat, photo_lng), make_point(pin_lat, pin_lng)))  # type: ignore[arg-type]
        )
        provenance["distance_m"] = round(gap or 0)
    if photo_taken_at is not None:
        taken = photo_taken_at if photo_taken_at.tzinfo else photo_taken_at.replace(tzinfo=UTC)
        provenance["age_days"] = max(0, (datetime.now(UTC) - taken).days)

    key = f"evidence/{datetime.now(UTC):%Y/%m}/{uuid.uuid4().hex}.jpg"
    stored_key = get_storage().put(key, img.data, img.media_type)
    evidence = Evidence(
        uploader_id=user.id,
        storage_key=stored_key,
        media_type=img.media_type,
        bytes=len(img.data),
        width=img.width,
        height=img.height,
        sha256=img.sha256,
        provenance=provenance,
    )
    db.add(evidence)
    db.commit()
    return evidence


def can_view_evidence(db: Session, user: User | None, evidence: Evidence) -> bool:
    if evidence.hidden and not issues.is_staff(user):
        return False
    if user is not None and (evidence.uploader_id == user.id or issues.is_staff(user)):
        return True
    if evidence.resolution_id is not None:
        res_issue = db.scalar(
            select(Resolution.issue_id).where(Resolution.id == evidence.resolution_id)
        )
        return res_issue is not None and (
            db.scalar(
                select(Issue.id).where(Issue.id == res_issue).where(issues.visible_issues(user))
            )
            is not None
        )
    if evidence.report_id is None:
        return False
    report = db.get(Report, evidence.report_id)
    if report is None or report.visibility != Visibility.PUBLIC:
        return False
    if report.moderation_state in (ModerationState.HELD, ModerationState.REJECTED):
        return False
    visible = db.scalar(
        select(Issue.id).where(Issue.id == report.issue_id).where(issues.visible_issues(user))
    )
    return visible is not None


def my_reports(db: Session, user: User) -> list[Any]:
    return list(
        db.execute(
            select(Report, Issue)
            .join(Issue, Issue.id == Report.issue_id)
            .where(Report.reporter_id == user.id)
            .order_by(Report.created_at.desc())
            .limit(200)
        ).all()
    )
