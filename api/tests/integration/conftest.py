"""Integration fixtures: a real PostgreSQL database migrated with Alembic, one FastAPI app and a
fixed clock that tests can move. Tables are truncated before each test."""

import logging
import os
from collections.abc import Iterator
from datetime import datetime
from itertools import count
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.clock import FixedClock
from app.config import Settings
from app.main import create_app

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://keepwarm:keepwarm@localhost:5432/keepwarm_test"
)
API = "/api/v1"
logging.getLogger("httpx2").setLevel(logging.WARNING)
NOW = datetime.fromisoformat("2026-12-30T09:00:00+08:00")  # a Wednesday in Kuala Lumpur
PASSWORD = "correct horse battery"
TABLES = (
    "activities, tasks, deal_events, deals, contacts, companies, stages, invites, sessions, "
    "users, workspaces"
)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)


def alembic_config(url: str) -> Config:
    here = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    cfg = Config(os.path.join(here, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "migrations"))
    cfg.set_main_option("sqlalchemy.url", make_url(url).render_as_string(hide_password=False))
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_URL)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(TEST_URL), "head")
    yield eng
    eng.dispose()


@pytest.fixture(scope="session")
def app(engine) -> FastAPI:
    return create_app(
        Settings(database_url=TEST_URL, login_max_failures=5, session_days=60, log_level="WARNING"),
        clock=FixedClock(NOW),
    )


@pytest.fixture
def clock(app) -> FixedClock:
    fixed = FixedClock(NOW)
    app.state.clock = fixed
    return fixed


@pytest.fixture(autouse=True)
def _clean(engine, clock) -> None:
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(app) -> Iterator[Session]:
    session = app.state.sessionmaker()
    yield session
    session.close()


class Api:
    """A browser-like client: keeps cookies and echoes the CSRF cookie on unsafe requests."""

    def __init__(self, app: FastAPI, *, fetch_csrf: bool = True) -> None:
        self.client = TestClient(app)
        if fetch_csrf:
            self.client.get(f"{API}/health")
        self.me: dict[str, Any] = {}

    def _headers(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.client.cookies.get("kw_csrf") or ""}

    def get(self, path: str, **kw: Any):
        return self.client.get(API + path, **kw)

    def post(self, path: str, json: Any = None, **kw: Any):
        return self.client.post(API + path, json=json, headers=self._headers(), **kw)

    def patch(self, path: str, json: Any = None, **kw: Any):
        return self.client.patch(API + path, json=json, headers=self._headers(), **kw)

    def put(self, path: str, json: Any = None, **kw: Any):
        return self.client.put(API + path, json=json, headers=self._headers(), **kw)

    def delete(self, path: str, **kw: Any):
        return self.client.delete(API + path, headers=self._headers(), **kw)

    @property
    def user_id(self) -> int:
        return int(self.me["user"]["id"])

    def ok(self, response, status: int = 200) -> Any:
        assert response.status_code == status, response.text
        return response.json() if response.content else None


_seq = count(1)


@pytest.fixture
def new_api(app):
    def make() -> Api:
        return Api(app)

    return make


@pytest.fixture
def register(new_api):
    def _register(workspace: str = "Acme", email: str | None = None, **extra: Any) -> Api:
        api = new_api()
        n = next(_seq)
        body = {
            "workspace_name": workspace,
            "name": extra.pop("name", f"Owner {n}"),
            "email": email or f"owner{n}@acme.example",
            "password": PASSWORD,
            "timezone": extra.pop("timezone", "Asia/Kuala_Lumpur"),
            "currency": extra.pop("currency", "MYR"),
        }
        api.me = api.ok(api.post("/auth/register", body), 201)
        return api

    return _register


@pytest.fixture
def owner(register) -> Api:
    return register()


@pytest.fixture
def invite(new_api):
    def _invite(by: Api, role: str = "member", name: str | None = None) -> Api:
        n = next(_seq)
        created = by.ok(by.post("/invites", {"email": f"mate{n}@acme.example", "role": role}), 201)
        api = new_api()
        api.me = api.ok(
            api.post(
                "/auth/join",
                {"token": created["token"], "name": name or f"Mate {n}", "password": PASSWORD},
            ),
            201,
        )
        return api

    return _invite


@pytest.fixture
def member(owner, invite) -> Api:
    return invite(owner, "member", "Mia Member")


@pytest.fixture
def admin(owner, invite) -> Api:
    return invite(owner, "admin", "Adam Admin")


def stage_ids(api: Api) -> list[int]:
    return [s["id"] for s in api.ok(api.get("/stages"))]


def make_deal(api: Api, **fields: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"title": "Signage refresh", "value_cents": 1000_00}
    body.update(fields)
    return api.ok(api.post("/deals", body), 201)
