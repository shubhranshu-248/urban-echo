"""Test setup: a real PostGIS database, migrated once, truncated between tests.

Set UE_TEST_DATABASE_URL (defaults to the local urban_echo_test database).
"""

import os
from collections.abc import Iterator

os.environ["UE_ENV"] = "test"
os.environ["UE_DATABASE_URL"] = os.environ.get(
    "UE_TEST_DATABASE_URL", "postgresql+psycopg://urban:urban@localhost:5432/urban_echo_test"
)
os.environ.setdefault("UE_AUTH_RATE_LIMIT", "1000")
os.environ.setdefault("UE_REPORT_RATE_LIMIT", "1000")
os.environ.setdefault("UE_UPLOAD_RATE_LIMIT", "1000")
os.environ["UE_STORAGE_BACKEND"] = "local"
os.environ["UE_MEDIA_DIR"] = os.path.join(os.path.dirname(__file__), ".media")

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from urban_echo.core.db import get_engine, get_sessionmaker
from urban_echo.identity.models import Role, User
from urban_echo.main import create_app

API_DIR = os.path.dirname(os.path.dirname(__file__))
TABLES = (
    "evidence, reports, issue_events, issues, audit_events, user_sessions, users, "
    "categories, areas, rate_limit_buckets"
)


@pytest.fixture(scope="session", autouse=True)
def migrated() -> None:
    cfg = Config(os.path.join(API_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(API_DIR, "alembic"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
def clean_db() -> Iterator[None]:
    yield
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sessionmaker()() as session:
        yield session


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(), headers={"x-requested-with": "urban-echo"})


def make_client() -> TestClient:
    return TestClient(create_app(), headers={"x-requested-with": "urban-echo"})


def register(client: TestClient, email: str = "asha@example.org", name: str = "Asha") -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "display_name": name, "password": "correct horse battery"},
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def admin_client(db: Session) -> TestClient:
    c = make_client()
    me = register(c, "admin@example.org", "Admin")
    user = db.get(User, me["id"])
    assert user is not None
    user.role = Role.ADMIN
    db.commit()
    return c
