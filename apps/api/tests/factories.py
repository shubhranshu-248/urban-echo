"""Helpers to build a realistic Nagpur scenario quickly in tests."""

import io
import uuid
from typing import Any

from PIL import Image
from sqlalchemy.orm import Session

from scripts.seed import CATEGORIES, DEMO_AREA  # type: ignore[import-not-found]
from urban_echo.taxonomy.models import Category

# Inside the Echo Nagar demo area (central Nagpur)
HERE = {"lat": 21.1460, "lng": 79.0880}
TEN_M_EAST = {"lat": 21.1460, "lng": 79.08810}
ONE_KM_AWAY = {"lat": 21.1370, "lng": 79.0880}


def seed(db: Session) -> dict[str, Category]:
    import json

    from sqlalchemy import func

    from urban_echo.geo.models import Area

    cats = {}
    for data in CATEGORIES:
        c = Category(**data)
        db.add(c)
        cats[data["slug"]] = c
    db.add(
        Area(
            slug=DEMO_AREA["slug"],
            name=DEMO_AREA["name"],
            boundary=func.ST_Multi(
                func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(DEMO_AREA["boundary"])), 4326)
            ),
        )
    )
    db.commit()
    return cats


def report_body(category_id: int, **over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "category_id": category_id,
        "description": "Deep pothole near the school gate, water collects in it.",
        **HERE,
        "idempotency_key": str(uuid.uuid4()),
    }
    body.update(over)
    return body


def jpeg_with_exif(gps: tuple[float, float] | None = None) -> bytes:
    """A small JPEG carrying EXIF (camera model and, optionally, GPS)."""
    img = Image.new("RGB", (320, 240), (120, 90, 60))
    exif = Image.Exif()
    exif[0x0110] = "TestCam 3000"  # camera model
    if gps:
        lat, lng = gps
        exif[0x8825] = {1: "N", 2: (lat, 0.0, 0.0), 3: "E", 4: (lng, 0.0, 0.0)}
    out = io.BytesIO()
    img.save(out, format="JPEG", exif=exif)
    return out.getvalue()
