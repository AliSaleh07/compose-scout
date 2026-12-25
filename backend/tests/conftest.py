import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["ACADEMY_DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://academy:devpass@127.0.0.1:5432/academy_test")
os.environ |= {"ACADEMY_SECRET_KEY": "test-0123456789abcdef0123456789abcdef", "ACADEMY_COOKIE_SECURE": "false", "ACADEMY_CONTENT_DIR": str(ROOT / "content"),
               "ACADEMY_ASSETS_DIR": tempfile.mkdtemp(), "ACADEMY_ADMIN_EMAIL": "admin@example.com", "ACADEMY_ADMIN_PASSWORD": "correct-horse-battery",
               "ACADEMY_LAB_RUNNER_URL": "http://runner.invalid", "ACADEMY_LAB_RUNNER_TOKEN": "t" * 40, "ACADEMY_LAB_TICKET_KEY": "k" * 40}

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import cli  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hasher  # noqa: E402

PW = "correct-horse-battery"


@pytest.fixture(scope="session", autouse=True)
def database():
    with engine.begin() as c:
        c.execute(text("drop schema public cascade"))
        c.execute(text("create schema public"))
    os.chdir(ROOT / "backend")
    command.upgrade(Config("alembic.ini"), "head")
    cli.bootstrap()
    cli.seed()


@pytest.fixture(autouse=True)
def clean():
    yield
    with engine.begin() as c:
        c.execute(text("truncate lesson_progress, attempts, exams, lab_sessions, card_states, project_progress, study_days, login_failures, refresh_tokens cascade"))
        c.execute(text("delete from users where email <> 'admin@example.com'"))


def login(email="admin@example.com", pw=PW):
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return c


@pytest.fixture
def admin():
    return login()


@pytest.fixture
def learner():
    with SessionLocal() as db:
        db.add(User(email="l@example.com", password_hash=hasher.hash(PW), settings={}))
        db.commit()
    return login("l@example.com")
