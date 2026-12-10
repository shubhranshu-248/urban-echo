def test_health_reports_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_openapi_is_served(client):
    assert client.get("/api/openapi.json").status_code == 200
