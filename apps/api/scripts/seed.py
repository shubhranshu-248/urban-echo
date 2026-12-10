"""Seed reference data. Safe to run repeatedly (upserts by slug / email).

Usage:
    uv run python scripts/seed.py
Optional: UE_SEED_ADMIN_EMAIL promotes that existing account to admin, or creates it
when UE_SEED_ADMIN_PASSWORD is also set.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sqlalchemy import func, select  # noqa: E402

from urban_echo.core.db import get_sessionmaker  # noqa: E402
from urban_echo.core.security import hash_password  # noqa: E402
from urban_echo.geo.models import Area, Place  # noqa: E402
from urban_echo.identity.models import Role, User  # noqa: E402
from urban_echo.issues import service as issues_service  # noqa: E402
from urban_echo.issues.models import Issue  # noqa: E402
from urban_echo.taxonomy.models import Category  # noqa: E402

# Radii and windows are starting assumptions (report 9.2: "tunable, not scientific truth").
CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "road-damage",
        "ack_hours": 48,
        "fix_days": 14,
        "name": "Road damage or pothole",
        "description": "Potholes, broken road surface, sunken patches.",
        "match_radius_m": 40,
        "recurrence_window_days": 365,
        "watch_days": 60,
        "base_severity": 60,
        "hazard_flags": [
            {
                "key": "vehicle_hazard",
                "label": "Could damage vehicles or cause falls",
                "weight": 25,
            },
            {"key": "near_school", "label": "On a route children use", "weight": 20},
            {"key": "waterlogged", "label": "Fills with water when it rains", "weight": 15},
        ],
    },
    {
        "slug": "streetlight",
        "ack_hours": 48,
        "fix_days": 7,
        "name": "Broken streetlight",
        "description": "Light not working, flickering or damaged pole.",
        "match_radius_m": 15,
        "recurrence_window_days": 180,
        "watch_days": 30,
        "base_severity": 45,
        "hazard_flags": [
            {"key": "dark_stretch", "label": "Leaves a stretch completely dark", "weight": 25},
            {"key": "exposed_wires", "label": "Exposed wires or damaged pole", "weight": 40},
        ],
    },
    {
        "slug": "waste",
        "ack_hours": 24,
        "fix_days": 3,
        "name": "Overflowing or dumped waste",
        "description": "Bins overflowing, garbage dumped in public space.",
        "match_radius_m": 80,
        "recurrence_window_days": 60,
        "watch_days": 14,
        "base_severity": 45,
        "hazard_flags": [
            {"key": "blocks_path", "label": "Blocks a footpath or road", "weight": 20},
            {"key": "burning", "label": "Being burned", "weight": 35},
        ],
    },
    {
        "slug": "drain-blocked",
        "ack_hours": 24,
        "fix_days": 5,
        "name": "Blocked drain",
        "description": "Clogged or overflowing drain or sewer opening.",
        "match_radius_m": 50,
        "recurrence_window_days": 120,
        "watch_days": 30,
        "base_severity": 55,
        "hazard_flags": [
            {"key": "open_drain", "label": "Open or uncovered drain", "weight": 35},
            {"key": "sewage", "label": "Sewage overflow", "weight": 30},
        ],
    },
    {
        "slug": "water-leak",
        "ack_hours": 24,
        "fix_days": 3,
        "name": "Water leakage",
        "description": "Leaking pipe or tap wasting water.",
        "match_radius_m": 30,
        "recurrence_window_days": 120,
        "watch_days": 30,
        "base_severity": 50,
        "hazard_flags": [
            {"key": "supply_affected", "label": "Homes losing water supply", "weight": 30},
        ],
    },
    {
        "slug": "footpath-damage",
        "ack_hours": 72,
        "fix_days": 21,
        "name": "Damaged footpath",
        "description": "Broken slabs, missing covers, obstructed walkway.",
        "match_radius_m": 30,
        "recurrence_window_days": 365,
        "watch_days": 60,
        "base_severity": 50,
        "hazard_flags": [
            {
                "key": "wheelchair_blocked",
                "label": "Blocks wheelchair or pram access",
                "weight": 30,
            },
            {"key": "open_cover", "label": "Missing manhole or drain cover", "weight": 45},
        ],
    },
    {
        "slug": "public-space",
        "ack_hours": 72,
        "fix_days": 30,
        "name": "Neglected public space",
        "description": "Park, playground or public area in disrepair.",
        "match_radius_m": 100,
        "recurrence_window_days": 180,
        "watch_days": 30,
        "base_severity": 35,
        "privacy_sensitive": False,
        "hazard_flags": [
            {"key": "broken_equipment", "label": "Broken play equipment", "weight": 30},
        ],
    },
]


# A fictional demo neighbourhood drawn over central Nagpur (report 26: use a fictional
# neighbourhood). Names are invented so nothing is attributed to a real ward.
DEMO_AREA = {
    "slug": "echo-nagar-demo",
    "name": "Echo Nagar (demo), Nagpur",
    "boundary": {
        "type": "Polygon",
        "coordinates": [
            [
                [79.0780, 21.1380],
                [79.0990, 21.1380],
                [79.0990, 21.1540],
                [79.0780, 21.1540],
                [79.0780, 21.1380],
            ]
        ],
    },
}

# Invented public places inside Echo Nagar, used for the priority "context" component.
DEMO_PLACES: list[tuple[str, str, float, float]] = [
    ("school", "Echo Nagar Primary School (demo)", 21.1466, 79.0874),
    ("school", "Lakeview High School (demo)", 21.1512, 79.0951),
    ("hospital", "Echo Nagar Community Hospital (demo)", 21.1418, 79.0932),
    ("bus_stop", "Echo Nagar Square bus stop (demo)", 21.1455, 79.0890),
    ("bus_stop", "Lake Road bus stop (demo)", 21.1505, 79.0935),
    ("bus_stop", "Hospital Gate bus stop (demo)", 21.1425, 79.0925),
    ("market", "Echo Nagar Weekly Market (demo)", 21.1440, 79.0850),
    ("park", "Echo Nagar Children's Park (demo)", 21.1490, 79.0820),
]


def seed_places(db: Any) -> None:
    for kind, name, lat, lng in DEMO_PLACES:
        if db.scalar(select(Place.id).where(Place.name == name)) is None:
            db.add(
                Place(
                    kind=kind, name=name, point=func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
                )
            )


def backfill_explanations(db: Any) -> None:
    """Cache score explanations for issues created before the cache existed."""
    todo = list(db.scalars(select(Issue).where(Issue.explain.is_(None))))
    for issue in todo:
        issue.explain = issues_service.explanation(db, issue)
    db.commit()
    if todo:
        print(f"Cached score explanations for {len(todo)} issues")


def main() -> None:
    with get_sessionmaker()() as db:
        for order, data in enumerate(CATEGORIES):
            existing = db.scalar(select(Category).where(Category.slug == data["slug"]))
            if existing is None:
                db.add(Category(**data, sort_order=order))
            else:
                for k, v in data.items():
                    setattr(existing, k, v)
                existing.sort_order = order
        if db.scalar(select(Area.id).where(Area.slug == DEMO_AREA["slug"])) is None:
            db.add(
                Area(
                    slug=DEMO_AREA["slug"],
                    name=DEMO_AREA["name"],
                    boundary=func.ST_Multi(
                        func.ST_SetSRID(
                            func.ST_GeomFromGeoJSON(json.dumps(DEMO_AREA["boundary"])), 4326
                        )
                    ),
                )
            )
        seed_places(db)
        email = os.environ.get("UE_SEED_ADMIN_EMAIL")
        password = os.environ.get("UE_SEED_ADMIN_PASSWORD")
        if email:
            email = email.strip().lower()
            admin = db.scalar(select(User).where(User.email == email))
            if admin is not None:
                # An existing account (e.g. the owner's own) is promoted; no password needed.
                admin.role = Role.ADMIN
            elif password:
                db.add(
                    User(
                        email=email,
                        display_name="Platform admin",
                        password_hash=hash_password(password),
                        role=Role.ADMIN,
                    )
                )
        db.commit()
        backfill_explanations(db)
    print(
        f"Seeded {len(CATEGORIES)} categories, the Nagpur demo area, {len(DEMO_PLACES)} places"
        + (" and an admin" if email else "")
    )


if __name__ == "__main__":
    main()
