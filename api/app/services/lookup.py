"""Workspace-scoped fetches. Anything outside the caller's workspace is simply "not found"."""

from typing import Any

from sqlalchemy import select

from app.deps import Ctx
from app.errors import Invalid, NotFound
from app.models import Company, Contact, Deal, Stage, Task, User


def _get[T](ctx: Ctx, model: type[T], ident: int, what: str, *, lock: bool = False) -> T:
    m: Any = model
    stmt = select(model).where(m.id == ident, m.workspace_id == ctx.workspace.id)
    if lock:
        stmt = stmt.with_for_update()
    row = ctx.db.scalars(stmt).one_or_none()
    if row is None:
        raise NotFound(what)
    return row


def get_deal(ctx: Ctx, ident: int, *, lock: bool = False) -> Deal:
    return _get(ctx, Deal, ident, "Deal", lock=lock)


def get_contact(ctx: Ctx, ident: int, *, lock: bool = False) -> Contact:
    return _get(ctx, Contact, ident, "Contact", lock=lock)


def get_company(ctx: Ctx, ident: int, *, lock: bool = False) -> Company:
    return _get(ctx, Company, ident, "Company", lock=lock)


def get_stage(ctx: Ctx, ident: int, *, lock: bool = False) -> Stage:
    return _get(ctx, Stage, ident, "Stage", lock=lock)


def get_task(ctx: Ctx, ident: int, *, lock: bool = False) -> Task:
    return _get(ctx, Task, ident, "Task", lock=lock)


def get_user(ctx: Ctx, ident: int, *, lock: bool = False) -> User:
    return _get(ctx, User, ident, "User", lock=lock)


def get_active_user(ctx: Ctx, ident: int, field: str = "owner_id") -> User:
    """A teammate who can own work: same workspace and not deactivated."""
    user = ctx.db.scalars(
        select(User).where(User.id == ident, User.workspace_id == ctx.workspace.id)
    ).one_or_none()
    if user is None or not user.active:
        raise Invalid(
            "Pick an active teammate",
            code="inactive_user",
            details=[{"field": field, "message": "Not an active teammate"}],
        )
    return user


def stages_in_order(ctx: Ctx) -> list[Stage]:
    return list(
        ctx.db.scalars(
            select(Stage).where(Stage.workspace_id == ctx.workspace.id).order_by(Stage.position)
        )
    )
