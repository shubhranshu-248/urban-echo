"""Matching engine v1 (upgrade U5, option A): transparent signals, no machine learning.

Each candidate issue gets four signal scores in [0, 1] and a weighted total. The weights
are starting assumptions (report 9.2) and carry a version so logged decisions can be
re-scored when they change. Every number comes with reason chips the UI can show.
"""

import re
from dataclasses import dataclass, field
from typing import Any

WEIGHTS_VERSION = "match-v1"
WEIGHTS = {"distance": 0.45, "category": 0.25, "text": 0.20, "time": 0.10}
STRONG = 0.75
POSSIBLE = 0.50

# Categories whose reports often describe the same underlying problem.
RELATED_CATEGORIES = {
    frozenset({"drain-blocked", "water-leak"}),
    frozenset({"road-damage", "footpath-damage"}),
    frozenset({"waste", "drain-blocked"}),
    frozenset({"waste", "public-space"}),
}

_STOPWORDS = frozenset(
    {
        *("the", "and", "for", "with", "are", "was", "were", "its", "this", "that"),
        *("there", "here", "from", "been", "very", "not", "has", "have", "had", "our"),
        *("your", "their", "they", "them", "some", "since", "outside", "opposite", "next"),
        *("road", "lane", "street", "area", "nagar", "please", "near"),
    }
)
_WORD = re.compile(r"[a-z]{3,}")


def search_radius_m(match_radius_m: int) -> float:
    """How far to look for candidates: five match radii, never under 150 m."""
    return max(150.0, match_radius_m * 5.0)


def distance_score(distance_m: float, match_radius_m: int) -> float:
    """1 inside the category's match radius, then falls linearly to 0 at three radii."""
    r = float(match_radius_m)
    if distance_m <= r:
        return 1.0
    return max(0.0, 1.0 - (distance_m - r) / (2.0 * r))


def category_score(a: str, b: str) -> float:
    if a == b:
        return 1.0
    return 0.5 if frozenset({a, b}) in RELATED_CATEGORIES else 0.0


def text_score(trigram_similarity: float | None) -> float | None:
    """pg_trgm similarity between descriptions, rescaled: 0.1 or less is noise, 0.4 is high."""
    if trigram_similarity is None:
        return None
    return round(min(1.0, max(0.0, (trigram_similarity - 0.1) / 0.3)), 3)


def time_score(days_since_observed: float, recurrence_window_days: int) -> float:
    """Recent observations are likelier the same problem; full credit for two weeks."""
    if days_since_observed <= 14:
        return 1.0
    span = max(1.0, recurrence_window_days - 14.0)
    return max(0.0, 1.0 - (days_since_observed - 14.0) / span)


def words(text: str) -> set[str]:
    out = set()
    for w in _WORD.findall(text.lower()):
        if w in _STOPWORDS:
            continue
        for suffix in ("ing", "ed", "s"):
            if len(w) > len(suffix) + 3 and w.endswith(suffix):
                w = w[: -len(suffix)]
                break
        out.add(w)
    return out


def shared_words(query: str, texts: list[str], limit: int = 3) -> list[str]:
    q = words(query)
    seen: set[str] = set()
    for t in texts:
        seen |= words(t)
    return sorted(q & seen)[:limit]


@dataclass
class Scored:
    distance: float
    category: float
    text: float | None
    time: float
    total: float = 0.0
    band: str = "weak"
    reasons: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "distance": round(self.distance, 3),
            "category": self.category,
            "text": self.text,
            "time": round(self.time, 3),
            "total": self.total,
            "band": self.band,
        }


def combine(distance: float, category: float, text: float | None, time: float) -> Scored:
    """Weighted total. Without a description yet, the text weight is shared out."""
    parts = {"distance": distance, "category": category, "time": time}
    if text is not None:
        parts["text"] = text
    weight_sum = sum(WEIGHTS[k] for k in parts)
    total = round(sum(WEIGHTS[k] * v for k, v in parts.items()) / weight_sum, 3)
    s = Scored(distance, category, text, time, total)
    # "Strong" needs the same category: a lamp is never the same issue as a pothole, and
    # related categories (drain vs leak) become "related" links, not one shared issue.
    if total >= STRONG and category == 1.0:
        s.band = "strong"
    elif total >= POSSIBLE:
        s.band = "possible"
    return s


def reasons(
    s: Scored, *, distance_m: float, category_relation: str, shared: list[str], days: float
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"key": "distance", "metres": round(distance_m)}]
    if category_relation != "different":
        out.append({"key": f"{category_relation}_category"})
    if shared:
        out.append({"key": "shared_words", "words": shared})
    out.append({"key": "last_seen", "days": round(days)})
    return out
