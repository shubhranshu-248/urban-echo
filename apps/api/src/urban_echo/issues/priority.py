"""Explainable priority (upgrade U7, option B, plus C's "what would raise this" hints).

Priority answers "what should be looked at first", which is different from severity
("how harmful") and confidence ("how sure"). Each component is 0-100 and shown with its
weight, so a resident or moderator can see exactly why one issue outranks another.
"""

import math
from dataclasses import dataclass, field
from typing import Any

WEIGHTS_VERSION = "priority-v1"
WEIGHTS = {
    "severity": 0.30,
    "support": 0.20,
    "context": 0.15,
    "recurrence": 0.15,
    "confidence": 0.10,
    "age": 0.10,
}
# Points for public places within PLACE_RADIUS_M of the issue.
PLACE_POINTS = {"hospital": 40, "school": 35, "bus_stop": 15, "market": 15, "park": 10}
PLACE_RADIUS_M = 150.0


@dataclass
class Component:
    key: str
    value: int
    detail: dict[str, Any] = field(default_factory=dict)

    @property
    def weight(self) -> float:
        return WEIGHTS[self.key]

    @property
    def points(self) -> float:
        return round(self.value * self.weight, 1)

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "weight": self.weight,
            "points": self.points,
            "detail": self.detail,
        }


def support_value(reporters: int, active_reporters_in_area: int) -> int:
    """Independent reporters, normalised by how busy the area is.

    In a quiet area two residents mean a lot; where many people report, more are needed
    for the same score. k is the reporter count that gives about 63 points.
    """
    k = max(1.5, math.sqrt(max(active_reporters_in_area, 1)) / 2)
    return round(100 * (1 - math.exp(-reporters / k)))


def age_value(days_open: float) -> int:
    """Grows over 60 days: long-ignored problems should rise, not sink."""
    return round(min(100.0, max(0.0, days_open) / 60 * 100))


def context_value(places: list[tuple[str, str, float]]) -> tuple[int, list[dict[str, Any]]]:
    """places: (kind, name, distance_m). Each kind counts once, nearest first."""
    seen: dict[str, tuple[str, float]] = {}
    for kind, name, dist in sorted(places, key=lambda p: p[2]):
        if kind in PLACE_POINTS and kind not in seen:
            seen[kind] = (name, dist)
    total = min(100, sum(PLACE_POINTS[k] for k in seen))
    detail = [{"kind": k, "name": n, "metres": round(d)} for k, (n, d) in sorted(seen.items())]
    return total, detail


def recurrence_value(recurrences: int) -> int:
    return min(100, 40 * recurrences)


def compute(
    *,
    severity: int,
    confidence: int,
    reporters: int,
    active_reporters_in_area: int,
    days_open: float,
    places: list[tuple[str, str, float]],
    recurrences: int,
) -> tuple[int, list[Component]]:
    ctx, ctx_detail = context_value(places)
    parts = [
        Component("severity", severity),
        Component(
            "support",
            support_value(reporters, active_reporters_in_area),
            {"reporters": reporters, "active_in_area": active_reporters_in_area},
        ),
        Component("context", ctx, {"places": ctx_detail}),
        Component("recurrence", recurrence_value(recurrences), {"times": recurrences}),
        Component("confidence", confidence),
        Component("age", age_value(days_open), {"days": round(days_open)}),
    ]
    return round(sum(p.points for p in parts)), parts


def hints(parts: list[Component], *, has_photo: bool, has_plausible_photo: bool) -> list[str]:
    """What evidence would legitimately raise this issue (never "shout louder")."""
    by = {p.key: p for p in parts}
    out = []
    if not has_photo:
        out.append("add_photo")
    elif not has_plausible_photo:
        out.append("add_located_photo")
    if by["support"].detail.get("reporters", 0) < 3:
        out.append("neighbours_confirm")
    if by["severity"].value < 70:
        out.append("mark_hazards")
    return out
