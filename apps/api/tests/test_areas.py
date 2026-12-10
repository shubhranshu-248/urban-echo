from tests.conftest import make_client, register

SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[85.80, 20.28], [85.81, 20.28], [85.81, 20.29], [85.80, 20.29], [85.80, 20.28]]
    ],
}


def test_admin_creates_area_and_public_reads_geojson(admin_client):
    r = admin_client.post(
        "/api/v1/areas", json={"slug": "demo-ward", "name": "Demo Ward", "boundary": SQUARE}
    )
    assert r.status_code == 201, r.text
    pub = make_client()
    assert [a["slug"] for a in pub.get("/api/v1/areas").json()] == ["demo-ward"]
    detail = pub.get("/api/v1/areas/demo-ward").json()
    assert detail["boundary"]["type"] == "MultiPolygon"


def test_self_intersecting_boundary_rejected(admin_client):
    bowtie = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]],
    }
    r = admin_client.post("/api/v1/areas", json={"slug": "bad", "name": "Bad", "boundary": bowtie})
    assert r.status_code == 422


def test_resident_cannot_create_area(client):
    register(client)
    r = client.post("/api/v1/areas", json={"slug": "x", "name": "X ward", "boundary": SQUARE})
    assert r.status_code == 403
