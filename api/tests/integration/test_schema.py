"""The database is the last line of defence: constraints, migrations and the published API
contract are checked here."""

import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.models import Base
from tests.integration.conftest import TEST_URL, alembic_config, make_deal

ROOT = Path(__file__).resolve().parents[3]


def test_models_match_migrations(engine):
    with engine.connect() as conn:
        diff = compare_metadata(
            MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata
        )
    assert diff == []


def test_migrations_downgrade_and_upgrade_cleanly():
    url = make_url(TEST_URL)
    scratch = f"{url.database}_migrations"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{scratch}"'))
        conn.execute(text(f'CREATE DATABASE "{scratch}"'))
    try:
        scratch_url = url.set(database=scratch).render_as_string(hide_password=False)
        cfg = alembic_config(scratch_url)
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
        eng = create_engine(scratch_url)
        with eng.connect() as conn:
            tables = conn.execute(
                text("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
            ).scalar()
        eng.dispose()
        assert tables == 12  # 11 app tables + alembic_version
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{scratch}"'))
        admin.dispose()


def _violates(db, sql: str, params: dict[str, Any], constraint: str) -> None:
    with pytest.raises(IntegrityError) as caught:
        db.execute(text(sql), params)
    db.rollback()
    assert getattr(caught.value.orig, "diag").constraint_name == constraint  # noqa: B009


def test_lost_deals_need_a_reason_and_closed_deals_a_date(owner, db):
    deal = make_deal(owner)
    _violates(
        db,
        "UPDATE deals SET status = 'lost', closed_at = now() WHERE id = :id",
        {"id": deal["id"]},
        "ck_deals_lost_reason_matches_status",
    )
    _violates(
        db,
        "UPDATE deals SET status = 'won' WHERE id = :id",
        {"id": deal["id"]},
        "ck_deals_closed_at_matches_status",
    )
    _violates(
        db,
        "UPDATE deals SET value_cents = -1 WHERE id = :id",
        {"id": deal["id"]},
        "ck_deals_value_not_negative",
    )


def test_database_allows_only_one_open_next_step(owner, db):
    deal = make_deal(owner, next_step={"title": "One", "due_date": "2027-01-04"})
    _violates(
        db,
        "INSERT INTO tasks (workspace_id, title, due_date, is_next_step, deal_id, assignee_id) "
        "VALUES (:ws, 'Two', '2027-01-05', true, :deal, :user)",
        {"ws": owner.me["workspace"]["id"], "deal": deal["id"], "user": owner.user_id},
        "uq_tasks_open_next_step_per_deal",
    )


def test_activities_need_a_subject(owner, db):
    _violates(
        db,
        "INSERT INTO activities (workspace_id, kind, body, occurred_at) "
        "VALUES (:ws, 'note', 'floating', now())",
        {"ws": owner.me["workspace"]["id"]},
        "ck_activities_has_subject",
    )


def test_stage_positions_are_unique_once_the_transaction_ends(owner, db):
    ws = owner.me["workspace"]["id"]
    db.execute(text("UPDATE stages SET position = 0 WHERE workspace_id = :ws"), {"ws": ws})
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_openapi_document_is_up_to_date(app):
    committed = yaml.safe_load((ROOT / "docs" / "openapi.yaml").read_text())
    assert committed == app.openapi(), (
        "docs/openapi.yaml is stale: run `python -m app.openapi > ../docs/openapi.yaml`"
    )


def test_every_route_is_documented(app):
    paths = app.openapi()["paths"]
    assert "/api/v1/deals/{deal_id}/win" in paths
    for path, operations in paths.items():
        for method, operation in operations.items():
            assert operation.get("summary"), f"{method.upper()} {path} has no summary"
    assert os.environ.get("TEST_DATABASE_URL", TEST_URL)
