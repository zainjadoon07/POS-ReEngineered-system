"""Shared test setup.

Every test gets a brand-new in-memory database, so tests never affect each
other. (Legacy tests all wrote files into the same test/ folder, CS-17.)
"""
import json
from datetime import date, datetime
from pathlib import Path

import pytest

from app import create_app
from app.config import TestConfig
from app.db import Database
from app.services import Services
from migration.migrate_legacy import migrate

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DATA = ROOT / "legacy" / "data-sample"
GOLDEN_FILE = Path(__file__).parent / "golden" / "legacy_golden.json"

FIXED_NOW = datetime(2026, 11, 22, 14, 30, 0)


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    import app.security
    monkeypatch.setattr(app.security, "HASH_METHOD", "pbkdf2:sha256:1000")


@pytest.fixture
def golden():
    return json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))


@pytest.fixture
def empty_db():
    db = Database("sqlite://")
    db.create_schema()
    return db


@pytest.fixture
def sample_db():
    """In-memory DB filled from legacy/data-sample by the real migration."""
    db = Database("sqlite://")
    migrate(db, SAMPLE_DATA)
    return db


@pytest.fixture
def make_services():
    """make_services(db) -> (Services, session). Uses a fixed clock."""
    sessions = []

    def _make(db, today=None, now=FIXED_NOW):
        session = db.new_session()
        sessions.append(session)
        svc = Services(session, TestConfig, today=(lambda: today) if today else None,
                       clock=lambda: now)
        return svc

    yield _make
    for s in sessions:
        s.close()


@pytest.fixture
def svc(sample_db, make_services):
    return make_services(sample_db)


@pytest.fixture
def app(sample_db):
    return create_app(TestConfig, database=sample_db)


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client):
    with client.session_transaction() as sess:
        sess.setdefault("_csrf", "test-token")
        return sess["_csrf"]


def post(client, url, data=None, **kwargs):
    data = dict(data or {})
    data["_csrf"] = csrf(client)
    return client.post(url, data=data, **kwargs)


@pytest.fixture
def logged_in(client):
    response = post(client, "/login", {"username": "Stacy", "password": "Dean56s"})
    assert response.status_code == 302
    return client
