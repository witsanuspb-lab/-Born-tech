"""Tests run on SQLite by default; set TEST_DATABASE_URL to use Postgres.

No test ever reaches LINE or an email provider: the `no_network` fixture
makes any real outbound HTTP call fail loudly.
"""
from __future__ import annotations

import datetime as dt
import os

import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("APP_ENV", "test")

from evcrm import db as dbmod  # noqa: E402
from evcrm import models  # noqa: E402,F401
from evcrm.settings import get_settings  # noqa: E402

TODAY = dt.date(2026, 11, 28)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, request, *a, **kw):
        raise AssertionError(f"test tried to reach the network: {request.url}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)


@pytest.fixture
def engine(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+pysqlite:///{tmp_path / 'test.db'}"
    is_sqlite = url.startswith("sqlite")
    eng = create_engine(url, connect_args={"check_same_thread": False, "timeout": 5} if is_sqlite else {})
    if is_sqlite:
        # pysqlite: let SQLAlchemy own BEGIN so SAVEPOINT/ROLLBACK behave like Postgres
        @event.listens_for(eng, "connect")
        def _connect(conn, _):
            conn.isolation_level = None
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA journal_mode=WAL")

        @event.listens_for(eng, "begin")
        def _begin(conn):
            conn.exec_driver_sql("BEGIN")
    dbmod.Base.metadata.drop_all(eng)
    dbmod.Base.metadata.create_all(eng)
    dbmod.configure(eng)
    yield eng
    dbmod.Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db(engine):
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture
def settings():
    get_settings.cache_clear()
    s = get_settings()
    yield s
    get_settings.cache_clear()


@pytest.fixture
def client(engine):
    from fastapi.testclient import TestClient

    from evcrm.main import create_app
    return TestClient(create_app())
