"""Community circles: a resident association (RWA) looks after its area together.

Members see the area's open issues and service timers, and above all the fix claims
waiting for a resident check, laid out as a short walking route ("fix-check walk").
Residents' "looks fixed" / "still there" observations are what verification runs on,
so circles turn the 72-hour challenge window into a neighbourhood habit.

Privacy: circles are visible to members only, and members see a count, never a list
of who else is in the circle. Joining needs the invite code the organiser shares.
"""

import math
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from urban_echo.circles.models import Circle, CircleMember
from urban_echo.core.config import get_settings
from urban_echo.core.geo import within_m
from urban_echo.identity.models import User
from urban_echo.issues import service as issues
from urban_echo.issues.models import OPEN_STATUSES, Issue, IssueStatus, Visibility
from urban_echo.lifecycle.models import Resolution
from urban_echo.partner import service as partner
from urban_echo.taxonomy.models import Category

MAX_ORGANISED = 3
MAX_JOINED = 10
WALK_STOPS = 10
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I
DEMO_CODE = "ECHODEMO"


class CircleError(ValueError):
    """Safe to show."""


def _code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def _center(circle_id: int) -> Any:
    return select(Circle.center).where(Circle.id == circle_id).scalar_subquery()


def _in_area(lat: float, lng: float) -> bool:
    min_lng, min_lat, max_lng, max_lat = get_settings().bbox
    return min_lng <= lng <= max_lng and min_lat <= lat <= max_lat


def create(
    db: Session, user: User, name: str, description: str, lat: float, lng: float, radius_m: int
) -> Circle:
    if not _in_area(lat, lng):
        raise CircleError("Choose a place inside the service area.")
    organised = db.scalar(
        select(func.count()).where(
            CircleMember.user_id == user.id, CircleMember.role == "organiser"
        )
    )
    if (organised or 0) >= MAX_ORGANISED:
        raise CircleError(f"You can organise up to {MAX_ORGANISED} circles.")
    circle = Circle(
        name=name.strip(),
        description=description.strip(),
        center=func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326),
        radius_m=radius_m,
        invite_code=_code(),
        created_by=user.id,
    )
    db.add(circle)
    db.flush()
    db.add(CircleMember(circle_id=circle.id, user_id=user.id, role="organiser"))
    return circle


def join(db: Session, user: User, code: str) -> Circle:
    circle = db.scalar(select(Circle).where(Circle.invite_code == code.strip().upper()))
    if circle is None:
        raise CircleError("That invite code doesn't match a circle. Check it with your organiser.")
    if membership(db, user.id, circle.id) is not None:
        return circle
    joined = db.scalar(select(func.count()).where(CircleMember.user_id == user.id))
    if (joined or 0) >= MAX_JOINED:
        raise CircleError(f"You can be in up to {MAX_JOINED} circles.")
    db.add(CircleMember(circle_id=circle.id, user_id=user.id, role="member"))
    return circle


def membership(db: Session, user_id: uuid.UUID, circle_id: int) -> CircleMember | None:
    return db.scalar(
        select(CircleMember).where(
            CircleMember.circle_id == circle_id, CircleMember.user_id == user_id
        )
    )


def leave(db: Session, user: User, circle_id: int) -> None:
    me = membership(db, user.id, circle_id)
    if me is None:
        return
    was_organiser = me.role == "organiser"
    db.delete(me)
    db.flush()
    if not was_organiser:
        return
    successor = db.scalar(
        select(CircleMember)
        .where(CircleMember.circle_id == circle_id)
        .order_by(CircleMember.created_at, CircleMember.id)
        .limit(1)
    )
    circle = db.get(Circle, circle_id)
    if successor is not None:
        successor.role = "organiser"  # the longest-standing member carries on
    elif circle is not None and not circle.synthetic:
        db.delete(circle)


def rotate_code(db: Session, user: User, circle_id: int) -> str:
    me = membership(db, user.id, circle_id)
    circle = db.get(Circle, circle_id)
    if me is None or me.role != "organiser" or circle is None:
        raise CircleError("Only the organiser can change the invite code.")
    circle.invite_code = _code()
    return circle.invite_code


def _members(db: Session, circle_id: int) -> int:
    return db.scalar(select(func.count()).where(CircleMember.circle_id == circle_id)) or 0


def _open_in(circle_id: int, radius_m: int) -> Any:
    return (
        select(func.count())
        .where(
            issues.visible_issues(None),
            Issue.status.in_(list(OPEN_STATUSES)),
            within_m(Issue.public_point, _center(circle_id), radius_m),
        )
        .scalar_subquery()
    )


def list_mine(db: Session, user: User) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Circle, CircleMember.role)
        .join(CircleMember, CircleMember.circle_id == Circle.id)
        .where(CircleMember.user_id == user.id)
        .order_by(Circle.name)
    ).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "role": role,
            "members": _members(db, c.id),
            "open_issues": db.scalar(select(_open_in(c.id, c.radius_m))) or 0,
            "synthetic": c.synthetic,
        }
        for c, role in rows
    ]


def demo_invite(db: Session) -> dict[str, str] | None:
    c = db.scalar(select(Circle).where(Circle.synthetic.is_(True)).order_by(Circle.id).limit(1))
    return {"name": c.name, "invite_code": c.invite_code} if c else None


def _walk(stops: list[dict[str, Any]], start: tuple[float, float]) -> list[dict[str, Any]]:
    """Greedy nearest-neighbour order: short enough for a morning walk, easy to explain."""
    route, here, left = [], start, list(stops)
    while left:
        nxt = min(left, key=lambda s: _metres(here, (s["lat"], s["lng"])))
        nxt["from_previous_m"] = round(_metres(here, (nxt["lat"], nxt["lng"])))
        route.append(nxt)
        left.remove(nxt)
        here = (nxt["lat"], nxt["lng"])
    return route


def _metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat = math.radians((a[0] + b[0]) / 2)
    dx = (b[1] - a[1]) * 111_320 * math.cos(lat)
    dy = (b[0] - a[0]) * 110_540
    return math.hypot(dx, dy)


def detail(db: Session, user: User, circle_id: int) -> dict[str, Any] | None:
    me = membership(db, user.id, circle_id)
    circle = db.get(Circle, circle_id)
    if me is None or circle is None:
        return None
    center = _center(circle_id)
    lat, lng = db.execute(select(func.ST_Y(center), func.ST_X(center))).one()
    in_zone = within_m(Issue.public_point, center, circle.radius_m)
    now = datetime.now(UTC)

    rows = db.execute(
        issues._summary_query()  # noqa: SLF001 (shared query shape)
        .add_columns(Category.ack_hours, Category.fix_days)
        .where(issues.visible_issues(None), Issue.status.in_(list(OPEN_STATUSES)), in_zone)
        .order_by(Issue.priority.desc())
        .limit(300)
    ).all()
    times = partner._stage_times(db, [r[0].id for r in rows])  # noqa: SLF001
    overdue = 0
    top: list[dict[str, Any]] = []
    for r in rows:
        issue: Issue = r[0]
        confirmed_at, acked_at = times.get(issue.id, (None, None))
        state = None
        if issue.status in partner.BOARD_STATUSES:
            sla = partner.sla_for(
                issue.status,
                confirmed_at or issue.created_at,
                acked_at,
                r.ack_hours,
                r.fix_days,
                now,
            )
            state = sla.state
            overdue += state == "breached"
        if len(top) < 8:
            top.append({"issue": issues._summary(r), "sla_state": state})  # noqa: SLF001

    latest = (
        select(Resolution.issue_id, func.max(Resolution.challenge_until).label("until"))
        .group_by(Resolution.issue_id)
        .subquery()
    )
    checks = db.execute(
        select(
            Issue.id,
            Issue.title,
            Category.slug,
            func.ST_Y(Issue.public_point),
            func.ST_X(Issue.public_point),
            latest.c.until,
        )
        .join(Category, Category.id == Issue.category_id)
        .join(latest, latest.c.issue_id == Issue.id)
        .where(
            Issue.status == IssueStatus.RESOLUTION_SUBMITTED,
            Issue.visibility == Visibility.PUBLIC,
            in_zone,
            # Only claims residents can still challenge: that is what the walk is for.
            latest.c.until > now,
        )
        .order_by(latest.c.until)
        .limit(WALK_STOPS)
    ).all()
    stops = [
        {
            "issue_id": i,
            "ref": f"UE-{i:05d}",
            "title": title,
            "category_slug": slug,
            "lat": round(y, 6),
            "lng": round(x, 6),
            "challenge_until": until,
            "challenge_open": until > now,
            "from_previous_m": 0,
        }
        for i, title, slug, y, x, until in checks
    ]
    return {
        "id": circle.id,
        "name": circle.name,
        "description": circle.description,
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "radius_m": circle.radius_m,
        "role": me.role,
        "members": _members(db, circle.id),
        "invite_code": circle.invite_code,
        "synthetic": circle.synthetic,
        "open_issues": len(rows),
        "overdue": overdue,
        "top_open": top,
        "walk": _walk(stops, (lat, lng)),
    }


def notify(
    db: Session, issue: Issue, kind: str, actor_id: uuid.UUID | None, skip: set[uuid.UUID]
) -> int:
    """Tell members of circles around the issue (once each, minus `skip`)."""
    from urban_echo.engage import service as engage  # noqa: PLC0415 (import cycle)

    if issue.visibility != Visibility.PUBLIC or issue.synthetic:
        return 0
    point = select(Issue.public_point).where(Issue.id == issue.id).scalar_subquery()
    rows = db.execute(
        select(CircleMember.user_id, Circle.name)
        .join(Circle, Circle.id == CircleMember.circle_id)
        .where(within_m(Circle.center, point, Circle.radius_m))  # type: ignore[arg-type]
        .order_by(Circle.id)
    ).all()
    sent: set[uuid.UUID] = set()
    for user_id, name in rows:
        if user_id in skip or user_id in sent or user_id == actor_id:
            continue
        engage._deliver(db, [user_id], issue.id, kind, {"circle": name})  # noqa: SLF001
        sent.add(user_id)
    return len(sent)


def ensure_demo(db: Session) -> Circle | None:
    """A labelled demo circle over the synthetic neighbourhood, joinable with a fixed code."""
    existing = db.scalar(select(Circle).where(Circle.invite_code == DEMO_CODE))
    if existing is not None:
        return existing
    centroid = db.execute(
        select(
            func.ST_Y(func.ST_Centroid(func.ST_Collect(Issue.public_point))),
            func.ST_X(func.ST_Centroid(func.ST_Collect(Issue.public_point))),
        ).where(Issue.synthetic.is_(True))
    ).one()
    if centroid[0] is None:
        return None
    circle = Circle(
        name="Echo Nagar Residents' Association (demo)",
        description="A demo circle over the synthetic Echo Nagar neighbourhood.",
        center=func.ST_SetSRID(func.ST_MakePoint(centroid[1], centroid[0]), 4326),
        radius_m=1500,
        invite_code=DEMO_CODE,
        synthetic=True,
    )
    db.add(circle)
    db.flush()
    return circle
