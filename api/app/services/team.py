"""Workspace settings, teammates (roles, rotation, deactivation) and invites."""

from datetime import timedelta

from sqlalchemy import func, select, update

from app import schemas as s
from app.config import Settings
from app.deps import Ctx
from app.domain.timeutil import is_valid_timezone
from app.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Deal, Invite, Task, User
from app.security import hash_token, new_token
from app.services import auth
from app.services.lookup import get_active_user, get_user


def update_workspace(ctx: Ctx, data: s.WorkspaceUpdate) -> None:
    ctx.require_admin()
    fields = data.model_dump(exclude_unset=True)
    if "timezone" in fields and not is_valid_timezone(fields["timezone"] or ""):
        raise Invalid(
            "Unknown time zone",
            details=[{"field": "timezone", "message": "Use an IANA name like Europe/London"}],
        )
    for key, value in fields.items():
        if value is None and key != "form_intro":
            continue
        setattr(ctx.workspace, key, value)
    ctx.db.commit()


def list_users(ctx: Ctx) -> list[User]:
    return list(
        ctx.db.scalars(
            select(User)
            .where(User.workspace_id == ctx.workspace.id)
            .order_by(User.active.desc(), User.name)
        )
    )


def _owner_count(ctx: Ctx) -> int:
    return (
        ctx.db.scalar(
            select(func.count()).where(
                User.workspace_id == ctx.workspace.id, User.role == "owner", User.active.is_(True)
            )
        )
        or 0
    )


def update_user(ctx: Ctx, user_id: int, data: s.UserUpdate) -> User:
    user = get_user(ctx, user_id, lock=True)
    fields = data.model_dump(exclude_unset=True)
    is_self = user.id == ctx.user.id
    if "role" in fields and fields["role"] != user.role:
        ctx.require_owner()
        if user.role == "owner" and _owner_count(ctx) <= 1:
            raise Conflict("A workspace needs at least one owner", code="last_owner")
    if ("name" in fields or "in_lead_rotation" in fields) and not is_self:
        ctx.require_admin()
        if user.role == "owner" and not ctx.is_owner:
            raise Forbidden("Only an owner can change another owner")
    for key, value in fields.items():
        if value is not None:
            setattr(user, key, value)
    ctx.db.commit()
    return user


def deactivate_user(ctx: Ctx, user_id: int, reassign_to: int | None) -> User:
    """Switch a teammate off. Their open deals and open tasks move to ``reassign_to``; their
    contacts and companies keep them as owner for the record."""
    ctx.require_admin()
    user = get_user(ctx, user_id, lock=True)
    if user.id == ctx.user.id:
        raise Conflict("You can't deactivate yourself", code="self_deactivation")
    if user.role == "owner" and not ctx.is_owner:
        raise Forbidden("Only an owner can deactivate an owner")
    if user.role == "owner" and _owner_count(ctx) <= 1:
        raise Conflict("A workspace needs at least one owner", code="last_owner")
    if not user.active:
        return user
    open_deals = (
        ctx.db.scalar(
            select(func.count()).where(
                Deal.workspace_id == ctx.workspace.id,
                Deal.owner_id == user.id,
                Deal.status == "open",
            )
        )
        or 0
    )
    open_tasks = (
        ctx.db.scalar(
            select(func.count()).where(
                Task.workspace_id == ctx.workspace.id,
                Task.assignee_id == user.id,
                Task.status == "open",
            )
        )
        or 0
    )
    if open_deals or open_tasks:
        if reassign_to is None:
            raise Invalid(
                f"{user.name} still has {open_deals} open deals and {open_tasks} open tasks. "
                "Choose who takes them over.",
                code="reassign_required",
                details={"open_deals": open_deals, "open_tasks": open_tasks},
            )
        if reassign_to == user.id:
            raise Invalid("Pick someone else to take over", code="reassign_required")
        heir = get_active_user(ctx, reassign_to, "reassign_to")
        ctx.db.execute(
            update(Deal)
            .where(
                Deal.workspace_id == ctx.workspace.id,
                Deal.owner_id == user.id,
                Deal.status == "open",
            )
            .values(owner_id=heir.id, updated_at=ctx.now)
        )
        ctx.db.execute(
            update(Task)
            .where(
                Task.workspace_id == ctx.workspace.id,
                Task.assignee_id == user.id,
                Task.status == "open",
            )
            .values(assignee_id=heir.id)
        )
    user.active = False
    user.in_lead_rotation = False
    auth.end_all_sessions(ctx.db, user.id)
    ctx.db.commit()
    return user


def reactivate_user(ctx: Ctx, user_id: int) -> User:
    ctx.require_admin()
    user = get_user(ctx, user_id, lock=True)
    user.active = True
    ctx.db.commit()
    return user


def create_invite(ctx: Ctx, settings: Settings, data: s.InviteIn) -> s.InviteCreated:
    ctx.require_admin()
    if data.role == "admin" and not ctx.is_owner:
        raise Forbidden("Only the owner can invite admins")
    if auth.email_taken(ctx.db, data.email):
        raise Conflict("An account with this email already exists", code="email_taken")
    token = new_token()
    invite = Invite(
        workspace_id=ctx.workspace.id,
        email=data.email,
        role=data.role,
        token_hash=hash_token(token),
        invited_by=ctx.user.id,
        expires_at=ctx.now + timedelta(days=settings.invite_days),
    )
    ctx.db.add(invite)
    ctx.db.commit()
    return s.InviteCreated(
        invite=s.InviteOut.model_validate(invite), token=token, join_path=f"/join/{token}"
    )


def list_invites(ctx: Ctx) -> list[Invite]:
    ctx.require_admin()
    return list(
        ctx.db.scalars(
            select(Invite)
            .where(
                Invite.workspace_id == ctx.workspace.id,
                Invite.accepted_at.is_(None),
                Invite.expires_at > ctx.now,
            )
            .order_by(Invite.created_at.desc())
        )
    )


def revoke_invite(ctx: Ctx, invite_id: int) -> None:
    ctx.require_admin()
    invite = ctx.db.scalars(
        select(Invite).where(Invite.id == invite_id, Invite.workspace_id == ctx.workspace.id)
    ).one_or_none()
    if invite is None or invite.accepted_at is not None:
        raise NotFound("Invite")
    ctx.db.delete(invite)
    ctx.db.commit()


def ensure_owner_field(ctx: Ctx, owner_id: int | None) -> int | None:
    """Validate an optional owner for contacts and companies."""
    if owner_id is None:
        return None
    return get_active_user(ctx, owner_id).id
