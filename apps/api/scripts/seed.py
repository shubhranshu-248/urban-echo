"""Seed reference data. Safe to run repeatedly (upserts by slug / email).

Usage:
    uv run python scripts/seed.py
Optional env vars create a first admin account:
    UE_SEED_ADMIN_EMAIL, UE_SEED_ADMIN_PASSWORD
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
from urban_echo.geo.models import Area  # noqa: E402
from urban_echo.identity.models import Role, User  # noqa: E402
from urban_echo.taxonomy.models import Category  # noqa: E402

# Radii and windows are starting assumptions (report 9.2: "tunable, not scientific truth").
CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "road-damage",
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
        email = os.environ.get("UE_SEED_ADMIN_EMAIL")
        password = os.environ.get("UE_SEED_ADMIN_PASSWORD")
        if email and password:
            email = email.strip().lower()
            admin = db.scalar(select(User).where(User.email == email))
            if admin is None:
                db.add(
                    User(
                        email=email,
                        display_name="Platform admin",
                        password_hash=hash_password(password),
                        role=Role.ADMIN,
                    )
                )
            else:
                admin.role = Role.ADMIN
        db.commit()
    print(
        f"Seeded {len(CATEGORIES)} categories, the Nagpur demo area"
        + (" and an admin" if email else "")
    )


if __name__ == "__main__":
    main()
