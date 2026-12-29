"""The activity log: calls, emails, meetings and notes, plus system entries written by Keepwarm.

Logging an activity on a deal "warms" it: ``deals.last_activity_at`` moves forward, which is
what the per-stage staleness rule measures."""

from datetime import datetime, timedelta

from sqlalchemy import select

from app import schemas as s
from app.deps import Ctx
from app.errors import Forbidden, Invalid, NotFound
from app.models import Activity, Deal
from app.services.lookup import get_company, get_contact, get_deal


def warm(deal: Deal, at: datetime) -> None:
    if at > deal.last_activity_at:
        deal.last_activity_at = at


def log_system(
    ctx: Ctx,
    body: str,
    *,
    deal_id: int | None = None,
    contact_id: int | None = None,
    company_id: int | None = None,
    user_id: int | None = None,
) -> Activity:
    activity = Activity(
        workspace_id=ctx.workspace.id,
        kind="system",
        body=body[:5000],
        occurred_at=ctx.now,
        deal_id=deal_id,
        contact_id=contact_id,
        company_id=company_id,
        user_id=user_id if user_id is not None else ctx.user.id,
    )
    ctx.db.add(activity)
    return activity


def list_activities(
    ctx: Ctx,
    deal_id: int | None,
    contact_id: int | None,
    company_id: int | None,
    limit: int,
) -> list[Activity]:
    stmt = select(Activity).where(Activity.workspace_id == ctx.workspace.id)
    if deal_id is not None:
        stmt = stmt.where(Activity.deal_id == deal_id)
    if contact_id is not None:
        stmt = stmt.where(Activity.contact_id == contact_id)
    if company_id is not None:
        stmt = stmt.where(Activity.company_id == company_id)
    return list(
        ctx.db.scalars(stmt.order_by(Activity.occurred_at.desc(), Activity.id.desc()).limit(limit))
    )


def create_activity(ctx: Ctx, data: s.ActivityIn) -> Activity:
    if data.deal_id is None and data.contact_id is None and data.company_id is None:
        raise Invalid("Log the activity against a deal, contact or company", code="no_subject")
    occurred_at = data.occurred_at or ctx.now
    if occurred_at.tzinfo is None:
        raise Invalid(
            "Include a time zone offset",
            details=[{"field": "occurred_at", "message": "Use ISO 8601 with an offset"}],
        )
    if occurred_at > ctx.now + timedelta(minutes=5):
        raise Invalid(
            "Activities record what already happened; schedule future work as a task",
            code="activity_in_future",
        )
    deal = get_deal(ctx, data.deal_id, lock=True) if data.deal_id is not None else None
    contact_id = data.contact_id
    company_id = data.company_id
    if contact_id is not None:
        get_contact(ctx, contact_id)
    if company_id is not None:
        get_company(ctx, company_id)
    if deal is not None:
        # A deal's activity also shows on its contact's and company's timelines.
        contact_id = contact_id if contact_id is not None else deal.contact_id
        company_id = company_id if company_id is not None else deal.company_id
        warm(deal, occurred_at)
    activity = Activity(
        workspace_id=ctx.workspace.id,
        kind=data.kind,
        body=data.body,
        occurred_at=occurred_at,
        deal_id=deal.id if deal else None,
        contact_id=contact_id,
        company_id=company_id,
        user_id=ctx.user.id,
    )
    ctx.db.add(activity)
    ctx.db.commit()
    return activity


def delete_activity(ctx: Ctx, activity_id: int) -> None:
    activity = ctx.db.scalars(
        select(Activity).where(
            Activity.id == activity_id, Activity.workspace_id == ctx.workspace.id
        )
    ).one_or_none()
    if activity is None:
        raise NotFound("Activity")
    if activity.kind == "system":
        raise Forbidden("System entries are part of the record and can't be deleted")
    if activity.user_id != ctx.user.id and not ctx.is_admin:
        raise Forbidden("Only the author or an admin can delete this entry")
    ctx.db.delete(activity)
    ctx.db.commit()
