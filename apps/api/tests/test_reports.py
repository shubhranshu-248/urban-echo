import io

import pytest
from PIL import Image
from sqlalchemy import func, select

from tests.conftest import make_client, register
from tests.factories import HERE, ONE_KM_AWAY, TEN_M_EAST, jpeg_with_exif, report_body, seed
from urban_echo.issues.models import Issue, IssueEvent


@pytest.fixture
def cats(db):
    return seed(db)


def test_report_creates_issue_with_auto_title_and_events(client, cats):
    register(client)
    r = client.post("/api/v1/reports", json=report_body(cats["road-damage"].id))
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["created_issue"] and not out["held_for_review"]
    detail = make_client().get(f"/api/v1/issues/{out['issue_id']}").json()
    assert detail["title"] == "Road damage or pothole in Echo Nagar (demo)"
    assert detail["area_name"] == "Echo Nagar (demo), Nagpur"
    assert detail["status"] == "submitted"
    assert detail["evidence_levels"] == ["reported", "platform_checked"]
    assert [e["type"] for e in detail["timeline"]] == ["issue.created", "report.added"]
    assert detail["point"] == pytest.approx(HERE)
    # reporter identity never appears publicly
    assert "reporter_id" not in str(detail)


def test_retry_with_same_idempotency_key_creates_nothing_new(client, cats, db):
    register(client)
    body = report_body(cats["road-damage"].id)
    first = client.post("/api/v1/reports", json=body).json()
    second = client.post("/api/v1/reports", json=body).json()
    assert first["report_id"] == second["report_id"]
    assert db.scalar(select(func.count()).select_from(Issue)) == 1


def test_pin_outside_nagpur_is_rejected(client, cats):
    register(client)
    r = client.post(
        "/api/v1/reports", json=report_body(cats["waste"].id, lat=19.07, lng=72.87)
    )  # Mumbai
    assert r.status_code == 422
    assert "outside" in r.json()["detail"]


def test_unknown_hazard_flags_are_dropped_and_severity_explained(client, cats):
    register(client)
    body = report_body(cats["road-damage"].id, hazard_flags=["near_school", "made_up"])
    issue_id = client.post("/api/v1/reports", json=body).json()["issue_id"]
    d = client.get(f"/api/v1/issues/{issue_id}").json()
    assert d["hazard_flags"] == ["near_school"]
    assert d["severity"] == 60 + 20
    assert {p["key"] for p in d["severity_parts"]} == {"category_base", "hazard:near_school"}


def test_personal_data_holds_report_and_hides_issue_from_public(client, cats, db):
    register(client)
    body = report_body(cats["waste"].id, description="Garbage dumped, call me on 98765 43210")
    out = client.post("/api/v1/reports", json=body).json()
    assert out["held_for_review"] and out["pii_flags"] == ["phone_number"]
    assert make_client().get(f"/api/v1/issues/{out['issue_id']}").status_code == 404
    assert client.get(f"/api/v1/issues/{out['issue_id']}").status_code == 200  # own report
    assert make_client().get("/api/v1/issues").json()["total"] == 0
    held = db.scalar(select(IssueEvent).where(IssueEvent.type == "report.held"))
    assert held is not None and "98765" not in str(held.data)


def test_second_resident_confirms_existing_issue(client, cats):
    register(client)
    cid = cats["road-damage"].id
    issue_id = client.post("/api/v1/reports", json=report_body(cid)).json()["issue_id"]
    other = make_client()
    register(other, "ravi@example.org", "Ravi")
    nearby = other.get("/api/v1/issues/nearby", params={**TEN_M_EAST, "category_id": cid}).json()
    assert nearby[0]["id"] == issue_id and nearby[0]["distance_m"] <= 15
    assert nearby[0]["same_category"] is True
    r = other.post(
        "/api/v1/reports",
        json=report_body(
            cid,
            **TEN_M_EAST,
            issue_id=issue_id,
            observation_type="still_present",
            match_reason={"distance_m": nearby[0]["distance_m"]},
        ),
    )
    assert r.status_code == 201 and r.json()["created_issue"] is False
    d = other.get(f"/api/v1/issues/{issue_id}").json()
    assert d["report_count"] == 2
    assert [rep["observation_type"] for rep in d["reports"]] == ["new", "still_present"]
    assert "independent_reporters" in {p["key"] for p in d["confidence_parts"]}
    assert d["reports"][1]["is_mine"] and not d["reports"][0]["is_mine"]


def test_link_rejected_when_far_or_other_category(client, cats):
    register(client)
    issue_id = client.post("/api/v1/reports", json=report_body(cats["road-damage"].id)).json()[
        "issue_id"
    ]
    far = client.post(
        "/api/v1/reports",
        json=report_body(cats["road-damage"].id, **ONE_KM_AWAY, issue_id=issue_id),
    )
    assert far.status_code == 422 and "too far" in far.json()["detail"]
    other_cat = client.post(
        "/api/v1/reports", json=report_body(cats["waste"].id, issue_id=issue_id)
    )
    assert other_cat.status_code == 422


def test_confirmation_requires_an_issue(client, cats):
    register(client)
    r = client.post(
        "/api/v1/reports",
        json=report_body(cats["road-damage"].id, observation_type="still_present"),
    )
    assert r.status_code == 422


def test_anonymous_cannot_report(client, cats):
    assert client.post("/api/v1/reports", json=report_body(cats["waste"].id)).status_code == 401


def test_list_filters_by_category_and_bbox(client, cats):
    register(client)
    client.post("/api/v1/reports", json=report_body(cats["road-damage"].id))
    client.post("/api/v1/reports", json=report_body(cats["waste"].id, **ONE_KM_AWAY))
    pub = make_client()
    assert pub.get("/api/v1/issues").json()["total"] == 2
    only_waste = pub.get("/api/v1/issues", params={"category": "waste"}).json()
    assert [i["category_slug"] for i in only_waste["items"]] == ["waste"]
    box = pub.get("/api/v1/issues", params={"bbox": "79.085,21.144,79.091,21.148"}).json()
    assert [i["category_slug"] for i in box["items"]] == ["road-damage"]
    assert pub.get("/api/v1/issues", params={"bbox": "nonsense"}).status_code == 422


def test_privacy_sensitive_category_blurs_public_point(client, cats, db):
    cats["waste"].privacy_sensitive = True
    db.commit()
    register(client)
    body = report_body(cats["waste"].id, lat=21.146123, lng=79.088777)
    issue_id = client.post("/api/v1/reports", json=body).json()["issue_id"]
    d = make_client().get(f"/api/v1/issues/{issue_id}").json()
    assert d["approximate_location"] is True
    assert d["point"] != {"lat": 21.146123, "lng": 79.088777}
    assert abs(d["point"]["lat"] - 21.146123) < 0.0005


def test_my_reports_lists_only_mine(client, cats):
    register(client)
    client.post("/api/v1/reports", json=report_body(cats["waste"].id))
    other = make_client()
    register(other, "b@example.org", "Bee")
    assert len(client.get("/api/v1/me/reports").json()) == 1
    assert other.get("/api/v1/me/reports").json() == []


# ---- evidence -------------------------------------------------------------------------


def _upload(c, data: bytes, **form):
    return c.post(
        "/api/v1/evidence",
        files={"file": ("photo.jpg", data, "image/jpeg")},
        data={k: str(v) for k, v in form.items()},
    )


def test_photo_is_stripped_and_provenance_recorded(client, cats):
    register(client)
    up = _upload(
        client,
        jpeg_with_exif(gps=(21.146, 79.088)),
        photo_lat=21.1461,
        photo_lng=79.0881,
        photo_taken_at="2026-12-10T08:00:00+00:00",
        pin_lat=HERE["lat"],
        pin_lng=HERE["lng"],
    )
    assert up.status_code == 201, up.text
    ev = up.json()
    assert ev["provenance"]["distance_m"] <= 20
    assert ev["provenance"]["has_gps"] is True
    raw = client.get(ev["url"]).content
    assert dict(Image.open(io.BytesIO(raw)).getexif()) == {}  # no GPS, no camera model
    # Unattached photos are private to their uploader
    assert make_client().get(ev["url"]).status_code == 404

    body = report_body(cats["road-damage"].id, evidence_ids=[ev["id"]])
    issue_id = client.post("/api/v1/reports", json=body).json()["issue_id"]
    d = make_client().get(f"/api/v1/issues/{issue_id}").json()
    assert len(d["reports"][0]["photos"]) == 1
    assert "photo_matches_place_and_time" in {p["key"] for p in d["confidence_parts"]}
    assert make_client().get(ev["url"]).status_code == 200


def test_cannot_attach_someone_elses_photo(client, cats):
    register(client)
    ev = _upload(client, jpeg_with_exif()).json()
    thief = make_client()
    register(thief, "t@example.org", "Thief")
    r = thief.post("/api/v1/reports", json=report_body(cats["waste"].id, evidence_ids=[ev["id"]]))
    assert r.status_code == 422


def test_non_image_upload_rejected(client):
    register(client)
    r = client.post(
        "/api/v1/evidence", files={"file": ("x.jpg", b"<?php echo 1; ?>", "image/jpeg")}
    )
    assert r.status_code == 422


def test_held_reports_photo_is_not_public(client, cats):
    register(client)
    ev = _upload(client, jpeg_with_exif()).json()
    body = report_body(
        cats["waste"].id, description="Dumped by car MH 31 AB 1234 again", evidence_ids=[ev["id"]]
    )
    out = client.post("/api/v1/reports", json=body).json()
    assert out["pii_flags"] == ["vehicle_plate"]
    assert make_client().get(ev["url"]).status_code == 404
