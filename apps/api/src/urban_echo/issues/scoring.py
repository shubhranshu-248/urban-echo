"""Severity and evidence confidence, kept separate (report 8.2).

Severity: how harmful the issue could be. Confidence: how strong the evidence is that
it exists as described. Every number comes with its parts so the UI can explain it.
Weights are starting assumptions to be evaluated, not truths (report 9.2).
"""

from dataclasses import dataclass
from typing import Any

PHOTO_PLAUSIBLE_METRES = 150
PHOTO_PLAUSIBLE_DAYS = 7


@dataclass(frozen=True)
class Part:
    key: str
    points: int

    def as_dict(self) -> dict[str, Any]:
        return {"key": self.key, "points": self.points}


def severity(
    base: int, hazard_defs: list[dict[str, Any]], selected: list[str]
) -> tuple[int, list[Part]]:
    parts = [Part("category_base", base)]
    weights = {h["key"]: int(h["weight"]) for h in hazard_defs}
    for key in selected:
        if key in weights:
            parts.append(Part(f"hazard:{key}", weights[key]))
    return min(100, sum(p.points for p in parts)), parts


def photo_is_plausible(provenance: dict[str, Any]) -> bool:
    distance = provenance.get("distance_m")
    age = provenance.get("age_days")
    return (
        distance is not None
        and distance <= PHOTO_PLAUSIBLE_METRES
        and age is not None
        and age <= PHOTO_PLAUSIBLE_DAYS
    )


def confidence(
    *,
    reporters: int,
    longest_description: int,
    photos: int,
    plausible_photos: int,
    moderator_confirmed: bool,
) -> tuple[int, list[Part]]:
    parts = [Part("reported_claim", 15)]
    if longest_description >= 30:
        parts.append(Part("clear_description", 15))
    if photos:
        parts.append(Part("photo_attached", 20))
    if plausible_photos:
        parts.append(Part("photo_matches_place_and_time", 15))
    if reporters > 1:
        parts.append(Part("independent_reporters", min(25, 10 * (reporters - 1))))
    if moderator_confirmed:
        parts.append(Part("moderator_confirmed", 20))
    return min(100, sum(p.points for p in parts)), parts
