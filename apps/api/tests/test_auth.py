from fastapi.testclient import TestClient
from sqlalchemy import select

from tests.conftest import make_client, register
from urban_echo.core.config import get_settings
from urban_echo.identity.models import UserSession
from urban_echo.main import create_app


def test_register_sets_session_and_me_works(client):
    me = register(client)
    assert me["role"] == "resident"
    assert "password_hash" not in me
    assert get_settings().session_cookie_name in client.cookies
    r = client.get("/api/v1/me")
    assert r.status_code == 200
    assert r.json()["email"] == "asha@example.org"


def test_email_is_case_insensitive_and_unique(client):
    register(client, "Asha@Example.org")
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "asha@example.org", "display_name": "Other", "password": "another long pw"},
    )
    assert r.status_code == 409


def test_short_password_rejected(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "x@example.org", "display_name": "X Y", "password": "short"},
    )
    assert r.status_code == 422


def test_login_wrong_password_gives_generic_error(client):
    register(client)
    fresh = make_client()
    r = fresh.post(
        "/api/v1/auth/login", json={"email": "asha@example.org", "password": "wrong password!"}
    )
    assert r.status_code == 401
    r2 = fresh.post("/api/v1/auth/login", json={"email": "nobody@example.org", "password": "x"})
    assert r2.status_code == 401
    assert r.json()["detail"] == r2.json()["detail"]


def test_login_then_logout_revokes_session(client, db):
    register(client)
    fresh = make_client()
    r = fresh.post(
        "/api/v1/auth/login",
        json={"email": "asha@example.org", "password": "correct horse battery"},
    )
    assert r.status_code == 200
    assert fresh.get("/api/v1/me").status_code == 200
    token = fresh.cookies.get(get_settings().session_cookie_name)
    assert fresh.post("/api/v1/auth/logout").status_code == 204
    # Replaying the old cookie must fail: the session row is gone.
    replay = make_client()
    replay.cookies.set(get_settings().session_cookie_name, token)
    assert replay.get("/api/v1/me").status_code == 401


def test_session_token_is_stored_hashed(client, db):
    register(client)
    token = client.cookies.get(get_settings().session_cookie_name)
    hashes = list(db.scalars(select(UserSession.token_hash)))
    assert hashes and token not in hashes


def test_me_requires_auth(client):
    assert client.get("/api/v1/me").status_code == 401


def test_state_change_without_csrf_header_is_refused():
    bare = TestClient(create_app())
    r = bare.post(
        "/api/v1/auth/register",
        json={"email": "a@example.org", "display_name": "Ab", "password": "long enough pw"},
    )
    assert r.status_code == 403


def test_login_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_rate_limit", 3)
    codes = [
        client.post(
            "/api/v1/auth/login", json={"email": "n@example.org", "password": "x"}
        ).status_code
        for _ in range(4)
    ]
    assert codes == [401, 401, 401, 429]
