"""SQLAlchemy models. The migrations in ``migrations/versions`` are the source of truth for the
schema; ``alembic check`` in CI fails if these models and the migrations drift apart.

Every business table carries ``workspace_id`` and child rows point at their parents through
composite ``(workspace_id, id)`` foreign keys, so the database itself refuses a row that links
two workspaces together.
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

ROLES = ("owner", "admin", "member")
DEAL_STATUSES = ("open", "won", "lost")
LOST_REASONS = ("price", "timing", "competitor", "no_decision", "no_fit", "other")
DEAL_SOURCES = ("manual", "web_form", "referral", "outbound", "event", "other")
ACTIVITY_KINDS = ("call", "email", "meeting", "note", "system")
TASK_STATUSES = ("open", "done", "cancelled")
EVENT_KINDS = ("created", "moved", "won", "lost", "reopened")


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug_format"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_format"),
        CheckConstraint("length(name) BETWEEN 1 AND 120", name="name_length"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    timezone: Mapped[str] = mapped_column(String(64))
    currency: Mapped[str] = mapped_column(String(3))
    form_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    form_intro: Mapped[str | None] = mapped_column(Text)
    # Id of the user who received the last web-form lead (round-robin cursor).
    lead_cursor: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint(_in("role", ROLES), name="role_valid"),
        CheckConstraint("failed_logins >= 0", name="failed_logins_positive"),
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(254))
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    in_lead_rotation: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    failed_logins: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class AuthSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = _created()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Invite(Base):
    __tablename__ = "invites"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="role_valid"),
        ForeignKeyConstraint(
            ["workspace_id", "invited_by"], ["users.workspace_id", "users.id"], ondelete="CASCADE"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[str] = mapped_column(String(10))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Stage(Base):
    __tablename__ = "stages"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        UniqueConstraint(
            "workspace_id", "position", deferrable=True, initially="DEFERRED"
        ),
        Index("uq_stages_workspace_id_name_lower", "workspace_id", text("lower(name)"), unique=True),
        CheckConstraint("probability BETWEEN 0 AND 100", name="probability_range"),
        CheckConstraint("rot_days BETWEEN 1 AND 365", name="rot_days_range"),
        CheckConstraint("position >= 0", name="position_positive"),
        CheckConstraint("length(name) BETWEEN 1 AND 60", name="name_length"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    position: Mapped[int] = mapped_column(Integer)
    probability: Mapped[int] = mapped_column(Integer)
    rot_days: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        Index(
            "uq_companies_workspace_id_name_lower", "workspace_id", text("lower(name)"), unique=True
        ),
        Index(
            "uq_companies_workspace_id_domain_lower",
            "workspace_id",
            text("lower(domain)"),
            unique=True,
            postgresql_where=text("domain IS NOT NULL"),
        ),
        ForeignKeyConstraint(
            ["workspace_id", "owner_id"],
            ["users.workspace_id", "users.id"],
            ondelete="SET NULL (owner_id)",
        ),
        CheckConstraint("length(name) BETWEEN 1 AND 160", name="name_length"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    domain: Mapped[str | None] = mapped_column(String(253))
    phone: Mapped[str | None] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        Index(
            "uq_contacts_workspace_id_email_lower",
            "workspace_id",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("email IS NOT NULL"),
        ),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            ondelete="SET NULL (company_id)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "owner_id"],
            ["users.workspace_id", "users.id"],
            ondelete="SET NULL (owner_id)",
        ),
        CheckConstraint("length(first_name) BETWEEN 1 AND 80", name="first_name_length"),
        Index("ix_contacts_workspace_id_company_id", "workspace_id", "company_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    company_id: Mapped[int | None] = mapped_column(BigInteger)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80), server_default=text("''"))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(40))
    title: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _created()


class Deal(Base):
    __tablename__ = "deals"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            ondelete="SET NULL (company_id)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "contact_id"],
            ["contacts.workspace_id", "contacts.id"],
            ondelete="SET NULL (contact_id)",
        ),
        ForeignKeyConstraint(["workspace_id", "owner_id"], ["users.workspace_id", "users.id"]),
        ForeignKeyConstraint(["workspace_id", "stage_id"], ["stages.workspace_id", "stages.id"]),
        CheckConstraint(_in("status", DEAL_STATUSES), name="status_valid"),
        CheckConstraint(_in("source", DEAL_SOURCES), name="source_valid"),
        CheckConstraint(
            f"lost_reason IS NULL OR {_in('lost_reason', LOST_REASONS)}", name="lost_reason_valid"
        ),
        CheckConstraint("(status = 'open') = (closed_at IS NULL)", name="closed_at_matches_status"),
        CheckConstraint(
            "(status = 'lost') = (lost_reason IS NOT NULL)", name="lost_reason_matches_status"
        ),
        CheckConstraint("value_cents >= 0", name="value_not_negative"),
        CheckConstraint("length(title) BETWEEN 1 AND 160", name="title_length"),
        Index("ix_deals_workspace_id_status_stage_id", "workspace_id", "status", "stage_id"),
        Index("ix_deals_workspace_id_contact_id", "workspace_id", "contact_id"),
        Index("ix_deals_workspace_id_company_id", "workspace_id", "company_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(160))
    company_id: Mapped[int | None] = mapped_column(BigInteger)
    contact_id: Mapped[int | None] = mapped_column(BigInteger)
    owner_id: Mapped[int] = mapped_column(BigInteger)
    stage_id: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(10), server_default=text("'open'"))
    value_cents: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    expected_close_date: Mapped[date | None] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(20), server_default=text("'manual'"))
    lost_reason: Mapped[str | None] = mapped_column(String(20))
    lost_note: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stage_entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DealEvent(Base):
    """Append-only history of a deal's stage moves and status changes (funnel, cycle time)."""

    __tablename__ = "deal_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "deal_id"], ["deals.workspace_id", "deals.id"], ondelete="CASCADE"
        ),
        CheckConstraint(_in("kind", EVENT_KINDS), name="kind_valid"),
        Index("ix_deal_events_workspace_id_deal_id", "workspace_id", "deal_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    deal_id: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(10))
    from_stage_id: Mapped[int | None] = mapped_column(ForeignKey("stages.id", ondelete="SET NULL"))
    to_stage_id: Mapped[int | None] = mapped_column(ForeignKey("stages.id", ondelete="SET NULL"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Activity(Base):
    __tablename__ = "activities"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "deal_id"],
            ["deals.workspace_id", "deals.id"],
            ondelete="SET NULL (deal_id)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "contact_id"],
            ["contacts.workspace_id", "contacts.id"],
            ondelete="SET NULL (contact_id)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            ondelete="SET NULL (company_id)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "user_id"],
            ["users.workspace_id", "users.id"],
            ondelete="SET NULL (user_id)",
        ),
        CheckConstraint(_in("kind", ACTIVITY_KINDS), name="kind_valid"),
        CheckConstraint(
            "num_nonnulls(deal_id, contact_id, company_id) >= 1", name="has_subject"
        ),
        CheckConstraint("length(body) BETWEEN 1 AND 5000", name="body_length"),
        Index("ix_activities_workspace_id_deal_id", "workspace_id", "deal_id"),
        Index("ix_activities_workspace_id_contact_id", "workspace_id", "contact_id"),
        Index("ix_activities_workspace_id_company_id", "workspace_id", "company_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10))
    body: Mapped[str] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deal_id: Mapped[int | None] = mapped_column(BigInteger)
    contact_id: Mapped[int | None] = mapped_column(BigInteger)
    company_id: Mapped[int | None] = mapped_column(BigInteger)
    user_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created()


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "deal_id"], ["deals.workspace_id", "deals.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "contact_id"],
            ["contacts.workspace_id", "contacts.id"],
            ondelete="SET NULL (contact_id)",
        ),
        ForeignKeyConstraint(["workspace_id", "assignee_id"], ["users.workspace_id", "users.id"]),
        ForeignKeyConstraint(
            ["workspace_id", "created_by"],
            ["users.workspace_id", "users.id"],
            ondelete="SET NULL (created_by)",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "completed_by"],
            ["users.workspace_id", "users.id"],
            ondelete="SET NULL (completed_by)",
        ),
        CheckConstraint(_in("status", TASK_STATUSES), name="status_valid"),
        CheckConstraint(
            "(status = 'open') = (completed_at IS NULL)", name="completed_at_matches_status"
        ),
        CheckConstraint("NOT is_next_step OR deal_id IS NOT NULL", name="next_step_needs_deal"),
        CheckConstraint("length(title) BETWEEN 1 AND 200", name="title_length"),
        # The core rule of Keepwarm: an open deal has at most one open next step.
        Index(
            "uq_tasks_open_next_step_per_deal",
            "deal_id",
            unique=True,
            postgresql_where=text("is_next_step AND status = 'open'"),
        ),
        Index("ix_tasks_workspace_id_assignee_id_status", "workspace_id", "assignee_id", "status"),
        Index("ix_tasks_workspace_id_deal_id", "workspace_id", "deal_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), server_default=text("'open'"))
    is_next_step: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    deal_id: Mapped[int | None] = mapped_column(BigInteger)
    contact_id: Mapped[int | None] = mapped_column(BigInteger)
    assignee_id: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[int | None] = mapped_column(BigInteger)
    completed_by: Mapped[int | None] = mapped_column(BigInteger)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
