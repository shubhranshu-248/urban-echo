"""The issue lifecycle as one declarative table (strategy doc, data model section).

Every status change in the system goes through `apply`, which checks the table: the
current state, the actor's role and whether a reason is required. Verification outcomes
(verified, needs more evidence, partially resolved, disputed) live on the Resolution
record and only move the issue along the edges drawn here (report 7.5 vs 10).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from urban_echo.identity.models import Role, User
from urban_echo.issues.models import Issue, IssueEvent
from urban_echo.issues.models import IssueStatus as S

SYSTEM = "system"
MOD, PARTNER, RESOLVER = Role.MODERATOR.value, Role.PARTNER.value, Role.RESOLVER.value


@dataclass(frozen=True)
class Transition:
    name: str
    sources: frozenset[S]
    target: S
    actors: frozenset[str]  # role values, or "system"
    reason_required: bool
    # "manual": the generic transitions endpoint; otherwise a dedicated flow drives it.
    via: str = "manual"


def _t(
    name: str, sources: set[S], target: S, actors: set[str], reason: bool, via: str = "manual"
) -> Transition:
    return Transition(name, frozenset(sources), target, frozenset(actors), reason, via)


TRANSITIONS: tuple[Transition, ...] = (
    _t("start_review", {S.SUBMITTED}, S.UNDER_REVIEW, {MOD}, False),
    _t("confirm", {S.SUBMITTED, S.UNDER_REVIEW}, S.CONFIRMED, {MOD}, False),
    _t("reject", {S.SUBMITTED, S.UNDER_REVIEW, S.CONFIRMED}, S.REJECTED, {MOD}, True),
    _t("restore", {S.REJECTED}, S.UNDER_REVIEW, {MOD}, True),
    _t("acknowledge", {S.CONFIRMED}, S.ACKNOWLEDGED, {PARTNER}, False),
    _t("assign", {S.ACKNOWLEDGED}, S.ASSIGNED, {PARTNER}, False),
    _t("start_work", {S.ACKNOWLEDGED, S.ASSIGNED}, S.IN_PROGRESS, {PARTNER, RESOLVER}, False),
    _t(
        "submit_resolution",
        {S.CONFIRMED, S.ACKNOWLEDGED, S.ASSIGNED, S.IN_PROGRESS},
        S.RESOLUTION_SUBMITTED,
        {PARTNER, RESOLVER},
        True,
        via="resolution",
    ),
    _t("verify", {S.RESOLUTION_SUBMITTED}, S.VERIFIED_RESOLVED, {MOD}, False, via="resolution"),
    _t(
        "reject_resolution",
        {S.RESOLUTION_SUBMITTED},
        S.IN_PROGRESS,
        {MOD, SYSTEM},
        True,
        via="resolution",
    ),
    _t("start_watch", {S.VERIFIED_RESOLVED}, S.WATCHING, {SYSTEM}, False, via="system"),
    _t("close", {S.VERIFIED_RESOLVED, S.WATCHING}, S.CLOSED, {SYSTEM}, False, via="system"),
    _t("reopen", {S.WATCHING}, S.CONFIRMED, {MOD, SYSTEM}, True),
)
BY_NAME = {t.name: t for t in TRANSITIONS}


class TransitionError(ValueError):
    """The move is not allowed; the message is safe to show."""


def _actor_key(actor: User | None) -> str:
    return SYSTEM if actor is None else actor.role.value


def can_act(t: Transition, actor: User | None) -> bool:
    key = _actor_key(actor)
    if key == SYSTEM:
        return SYSTEM in t.actors
    # Admins may do any human step; nobody but the system does system steps.
    return key in t.actors or (key == Role.ADMIN.value and bool(t.actors - {SYSTEM}))


def available(issue: Issue, actor: User | None, via: str = "manual") -> list[Transition]:
    return [
        t for t in TRANSITIONS if t.via == via and issue.status in t.sources and can_act(t, actor)
    ]


def apply(
    db: Session,
    issue: Issue,
    name: str,
    actor: User | None,
    reason: str | None = None,
    data: dict[str, Any] | None = None,
    watch_days: int = 30,
) -> Transition:
    t = BY_NAME.get(name)
    if t is None:
        raise TransitionError("Unknown action.")
    if issue.status not in t.sources:
        raise TransitionError(
            f"This issue is {issue.status.value.replace('_', ' ')}; that step is not possible now."
        )
    if not can_act(t, actor):
        raise TransitionError("Your role cannot take this step.")
    if actor is not None and actor.is_demo and not issue.synthetic:
        from urban_echo.core.demo import MESSAGE  # noqa: PLC0415

        raise TransitionError(MESSAGE)
    reason = (reason or "").strip() or None
    if t.reason_required and not reason:
        raise TransitionError("Please give a reason for this step.")

    before = issue.status
    issue.status = t.target
    now = datetime.now(UTC)
    if t.target == S.VERIFIED_RESOLVED:
        issue.resolved_at = now
    if t.target == S.WATCHING:
        issue.watch_until = now + timedelta(days=watch_days)
    if name == "reopen":
        # The fix did not hold; recurrence statistics read this from the timeline.
        issue.resolved_at = None
        issue.watch_until = None
        issue.assignee_id = None  # the work is re-planned from the start
    db.add(
        IssueEvent(
            issue_id=issue.id,
            actor_id=actor.id if actor else None,
            actor_role=_actor_key(actor),
            type="status.changed",
            from_status=before.value,
            to_status=t.target.value,
            reason=reason,
            data={"action": name, **(data or {})},
        )
    )
    from urban_echo.engage import service as engage  # noqa: PLC0415 (import cycle)

    engage.on_status_change(db, issue, name, actor.id if actor else None, reason)
    from urban_echo.webhooks import service as webhooks  # noqa: PLC0415 (import cycle)

    webhooks.on_status_change(db, issue, name, before.value)
    return t
