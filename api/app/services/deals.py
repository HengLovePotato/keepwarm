"""Deals: creation with a next step, stage moves, win/lose/reopen, the board and the
"needs attention" queue. Every state change locks the deal row first (SELECT ... FOR UPDATE), so
two people clicking at once can't both win the same deal or move it twice."""

from sqlalchemy import delete, func, or_, select, update

from app import schemas as s
from app.deps import Ctx
from app.domain import pipeline
from app.errors import Forbidden
from app.models import Activity, Company, Contact, Deal, DealEvent, Stage, Task, User
from app.services.activities import log_system, warm
from app.services.lookup import (
    get_active_user,
    get_company,
    get_contact,
    get_deal,
    get_stage,
    stages_in_order,
)
from app.services.present import present_deals
from app.services.stages import list_stages


def can_edit(ctx: Ctx, deal: Deal) -> bool:
    return ctx.is_admin or deal.owner_id == ctx.user.id


def require_edit(ctx: Ctx, deal: Deal) -> None:
    if not can_edit(ctx, deal):
        raise Forbidden("Only the deal owner or an admin can change this deal")


def _event(ctx: Ctx, deal: Deal, kind: str, from_stage: int | None, to_stage: int | None) -> None:
    ctx.db.add(
        DealEvent(
            workspace_id=ctx.workspace.id,
            deal_id=deal.id,
            kind=kind,
            from_stage_id=from_stage,
            to_stage_id=to_stage,
            user_id=ctx.user.id,
            at=ctx.now,
        )
    )


def add_next_step(ctx: Ctx, deal: Deal, step: s.NextStepIn) -> Task:
    pipeline.check_next_step_due(step.due_date, ctx.today)
    assignee = (
        get_active_user(ctx, step.assignee_id, "next_step.assignee_id").id
        if step.assignee_id
        else deal.owner_id
    )
    task = Task(
        workspace_id=ctx.workspace.id,
        title=step.title,
        due_date=step.due_date,
        is_next_step=True,
        deal_id=deal.id,
        contact_id=deal.contact_id,
        assignee_id=assignee,
        created_by=ctx.user.id,
    )
    ctx.db.add(task)
    return task


def create_deal(ctx: Ctx, data: s.DealIn) -> Deal:
    stage = get_stage(ctx, data.stage_id) if data.stage_id else stages_in_order(ctx)[0]
    owner = get_active_user(ctx, data.owner_id) if data.owner_id else ctx.user
    contact = get_contact(ctx, data.contact_id) if data.contact_id else None
    company_id = data.company_id
    if company_id is not None:
        get_company(ctx, company_id)
    elif contact is not None:
        company_id = contact.company_id
    if data.next_step is not None:
        pipeline.check_next_step_due(data.next_step.due_date, ctx.today)
    deal = Deal(
        workspace_id=ctx.workspace.id,
        title=data.title,
        value_cents=data.value_cents,
        stage_id=stage.id,
        company_id=company_id,
        contact_id=contact.id if contact else None,
        owner_id=owner.id,
        expected_close_date=data.expected_close_date,
        source=data.source,
        status="open",
        stage_entered_at=ctx.now,
        last_activity_at=ctx.now,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(deal)
    ctx.db.flush()
    _event(ctx, deal, "created", None, stage.id)
    if data.next_step is not None:
        add_next_step(ctx, deal, data.next_step)
    log_system(ctx, f"Deal created in {stage.name}", deal_id=deal.id, contact_id=deal.contact_id)
    ctx.db.commit()
    return deal


def update_deal(ctx: Ctx, deal_id: int, data: s.DealUpdate) -> Deal:
    deal = get_deal(ctx, deal_id, lock=True)
    require_edit(ctx, deal)
    fields = data.model_dump(exclude_unset=True)
    for required in ("title", "value_cents", "owner_id", "source"):
        if required in fields and fields[required] is None:
            fields.pop(required)
    if fields.get("company_id") is not None:
        get_company(ctx, fields["company_id"])
    if fields.get("contact_id") is not None:
        contact = get_contact(ctx, fields["contact_id"])
        if "company_id" not in fields and deal.company_id is None:
            fields["company_id"] = contact.company_id
    if "owner_id" in fields and fields["owner_id"] != deal.owner_id:
        new_owner = get_active_user(ctx, fields["owner_id"])
        old_owner = ctx.db.get_one(User, deal.owner_id)
        # The next step follows the deal if the old owner was the one doing it.
        ctx.db.execute(
            update(Task)
            .where(
                Task.deal_id == deal.id,
                Task.is_next_step.is_(True),
                Task.status == "open",
                Task.assignee_id == deal.owner_id,
            )
            .values(assignee_id=new_owner.id)
        )
        log_system(ctx, f"Owner changed from {old_owner.name} to {new_owner.name}", deal_id=deal.id)
    for key, value in fields.items():
        setattr(deal, key, value)
    deal.updated_at = ctx.now
    ctx.db.commit()
    return deal


def move_deal(ctx: Ctx, deal_id: int, stage_id: int) -> Deal:
    deal = get_deal(ctx, deal_id, lock=True)
    require_edit(ctx, deal)
    pipeline.check_move(deal.status, deal.stage_id, stage_id)
    to_stage = get_stage(ctx, stage_id)
    from_stage = ctx.db.get_one(Stage, deal.stage_id)
    _event(ctx, deal, "moved", deal.stage_id, to_stage.id)
    deal.stage_id = to_stage.id
    deal.stage_entered_at = ctx.now
    deal.updated_at = ctx.now
    warm(deal, ctx.now)
    log_system(ctx, f"Moved from {from_stage.name} to {to_stage.name}", deal_id=deal.id)
    ctx.db.commit()
    return deal


def _cancel_next_step(ctx: Ctx, deal: Deal) -> None:
    ctx.db.execute(
        update(Task)
        .where(Task.deal_id == deal.id, Task.is_next_step.is_(True), Task.status == "open")
        .values(status="cancelled", completed_at=ctx.now, completed_by=ctx.user.id)
    )


def win_deal(ctx: Ctx, deal_id: int) -> Deal:
    deal = get_deal(ctx, deal_id, lock=True)
    require_edit(ctx, deal)
    pipeline.check_win(deal.status, deal.value_cents)
    deal.status = "won"
    deal.closed_at = ctx.now
    deal.updated_at = ctx.now
    _cancel_next_step(ctx, deal)
    _event(ctx, deal, "won", deal.stage_id, None)
    log_system(ctx, "Marked as won", deal_id=deal.id, contact_id=deal.contact_id)
    ctx.db.commit()
    return deal


def lose_deal(ctx: Ctx, deal_id: int, data: s.LoseIn) -> Deal:
    deal = get_deal(ctx, deal_id, lock=True)
    require_edit(ctx, deal)
    pipeline.check_lose(deal.status, data.reason)
    deal.status = "lost"
    deal.lost_reason = data.reason
    deal.lost_note = data.note
    deal.closed_at = ctx.now
    deal.updated_at = ctx.now
    _cancel_next_step(ctx, deal)
    _event(ctx, deal, "lost", deal.stage_id, None)
    reason = data.reason.replace("_", " ")
    log_system(ctx, f"Marked as lost ({reason})", deal_id=deal.id, contact_id=deal.contact_id)
    ctx.db.commit()
    return deal


def reopen_deal(ctx: Ctx, deal_id: int, data: s.ReopenIn) -> Deal:
    deal = get_deal(ctx, deal_id, lock=True)
    require_edit(ctx, deal)
    pipeline.check_reopen(deal.status, data.next_step.due_date, ctx.today)
    was = deal.status
    deal.status = "open"
    deal.closed_at = None
    deal.lost_reason = None
    deal.lost_note = None
    deal.stage_entered_at = ctx.now
    deal.updated_at = ctx.now
    warm(deal, ctx.now)
    _event(ctx, deal, "reopened", None, deal.stage_id)
    add_next_step(ctx, deal, data.next_step)
    log_system(ctx, f"Reopened (was {was})", deal_id=deal.id)
    ctx.db.commit()
    return deal


def delete_deal(ctx: Ctx, deal_id: int) -> None:
    """Admins only. Tasks, history and system entries go with the deal, as do activities that
    were only about the deal; calls, emails and notes also filed under the contact or company
    stay there, and a note records the deletion."""
    ctx.require_admin()
    deal = get_deal(ctx, deal_id, lock=True)
    ctx.db.execute(
        delete(Activity).where(
            Activity.workspace_id == ctx.workspace.id,
            Activity.deal_id == deal.id,
            or_(
                Activity.kind == "system",
                (Activity.contact_id.is_(None) & Activity.company_id.is_(None)),
            ),
        )
    )
    if deal.contact_id is not None or deal.company_id is not None:
        log_system(
            ctx,
            f"Deal \u201c{deal.title}\u201d was deleted by {ctx.user.name}",
            contact_id=deal.contact_id,
            company_id=deal.company_id,
        )
    ctx.db.delete(deal)
    ctx.db.commit()


def list_deals(
    ctx: Ctx,
    *,
    status: str | None,
    stage_id: int | None,
    owner_id: int | None,
    company_id: int | None,
    contact_id: int | None,
    q: str | None,
    limit: int,
    offset: int,
) -> tuple[list[s.DealOut], int]:
    stmt = select(Deal).where(Deal.workspace_id == ctx.workspace.id)
    for column, value in (
        (Deal.status, status),
        (Deal.stage_id, stage_id),
        (Deal.owner_id, owner_id),
        (Deal.company_id, company_id),
        (Deal.contact_id, contact_id),
    ):
        if value is not None:
            stmt = stmt.where(column == value)
    if q:
        like = f"%{q.strip()}%"
        stmt = (
            stmt.outerjoin(
                Company,
                (Company.id == Deal.company_id) & (Company.workspace_id == Deal.workspace_id),
            )
            .outerjoin(
                Contact,
                (Contact.id == Deal.contact_id) & (Contact.workspace_id == Deal.workspace_id),
            )
            .where(
                or_(
                    Deal.title.ilike(like),
                    Company.name.ilike(like),
                    (Contact.first_name + " " + Contact.last_name).ilike(like),
                )
            )
        )
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = ctx.db.scalars(
        stmt.order_by(Deal.updated_at.desc(), Deal.id.desc()).limit(limit).offset(offset)
    )
    return present_deals(ctx, list(rows)), total


def _open_deals(ctx: Ctx, owner_id: int | None) -> list[Deal]:
    stmt = select(Deal).where(Deal.workspace_id == ctx.workspace.id, Deal.status == "open")
    if owner_id is not None:
        stmt = stmt.where(Deal.owner_id == owner_id)
    return list(ctx.db.scalars(stmt))


def needs_attention(ctx: Ctx, owner_id: int | None, limit: int) -> list[s.DealOut]:
    presented = [d for d in present_deals(ctx, _open_deals(ctx, owner_id)) if d.attention.flags]
    weights = pipeline.FLAG_WEIGHT

    def key(d: s.DealOut) -> tuple[int, ...]:
        score = sum(weights[pipeline.Flag(f)] for f in d.attention.flags)
        return (-score, -d.attention.days_since_activity, -d.value_cents, d.id)

    return sorted(presented, key=key)[:limit]


def board(ctx: Ctx, owner_id: int | None) -> s.BoardOut:
    stages = list_stages(ctx)
    deals = present_deals(ctx, _open_deals(ctx, owner_id))
    columns = []
    for stage in stages:
        in_stage = sorted(
            (d for d in deals if d.stage.id == stage.id),
            key=lambda d: (-len(d.attention.flags), d.stage_entered_at),
        )
        columns.append(
            s.BoardColumn(
                stage=stage,
                deals=in_stage,
                total_cents=sum(d.value_cents for d in in_stage),
                weighted_cents=sum(d.weighted_cents for d in in_stage),
            )
        )
    return s.BoardOut(columns=columns, currency=ctx.workspace.currency)


def detail(ctx: Ctx, deal_id: int) -> s.DealDetail:
    deal = get_deal(ctx, deal_id)
    base = present_deals(ctx, [deal])[0]
    stages = {
        st.id: st.name
        for st in ctx.db.scalars(select(Stage).where(Stage.workspace_id == ctx.workspace.id))
    }
    events = list(
        ctx.db.scalars(
            select(DealEvent)
            .where(DealEvent.workspace_id == ctx.workspace.id, DealEvent.deal_id == deal.id)
            .order_by(DealEvent.at, DealEvent.id)
        )
    )
    names = {
        r.id: r.name
        for r in ctx.db.execute(
            select(User.id, User.name).where(User.id.in_({e.user_id for e in events if e.user_id}))
        )
    }
    return s.DealDetail(
        **base.model_dump(),
        events=[
            s.DealEventOut(
                id=e.id,
                kind=e.kind,
                from_stage=stages.get(e.from_stage_id) if e.from_stage_id else None,
                to_stage=stages.get(e.to_stage_id) if e.to_stage_id else None,
                user=names.get(e.user_id) if e.user_id else None,
                at=e.at,
            )
            for e in events
        ],
    )
