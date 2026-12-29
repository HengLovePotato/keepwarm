"""Turn rows into response models, loading related names in bulk (no N+1 queries)."""

from collections.abc import Iterable, Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute

from app import schemas as s
from app.deps import Ctx
from app.domain.pipeline import DealSnapshot, assess, weighted_cents
from app.domain.timeutil import local_date
from app.models import Activity, Company, Contact, Deal, Stage, Task, User


def full_name(contact: Contact) -> str:
    return f"{contact.first_name} {contact.last_name}".strip()


def _ids(values: Iterable[int | None]) -> set[int]:
    return {v for v in values if v is not None}


def user_refs(ctx: Ctx, ids: Iterable[int | None]) -> dict[int, s.Ref]:
    wanted = _ids(ids)
    if not wanted:
        return {}
    rows = ctx.db.execute(select(User.id, User.name).where(User.id.in_(wanted))).all()
    return {r.id: s.Ref(id=r.id, name=r.name) for r in rows}


def company_refs(ctx: Ctx, ids: Iterable[int | None]) -> dict[int, s.Ref]:
    wanted = _ids(ids)
    if not wanted:
        return {}
    rows = ctx.db.execute(
        select(Company.id, Company.name).where(
            Company.workspace_id == ctx.workspace.id, Company.id.in_(wanted)
        )
    ).all()
    return {r.id: s.Ref(id=r.id, name=r.name) for r in rows}


def contact_refs(ctx: Ctx, ids: Iterable[int | None]) -> dict[int, s.Ref]:
    wanted = _ids(ids)
    if not wanted:
        return {}
    rows = ctx.db.scalars(
        select(Contact).where(Contact.workspace_id == ctx.workspace.id, Contact.id.in_(wanted))
    ).all()
    return {c.id: s.Ref(id=c.id, name=full_name(c)) for c in rows}


def deal_refs(ctx: Ctx, ids: Iterable[int | None]) -> dict[int, s.DealRef]:
    wanted = _ids(ids)
    if not wanted:
        return {}
    rows = ctx.db.execute(
        select(Deal.id, Deal.title).where(
            Deal.workspace_id == ctx.workspace.id, Deal.id.in_(wanted)
        )
    ).all()
    return {r.id: s.DealRef(id=r.id, title=r.title) for r in rows}


def open_next_steps(ctx: Ctx, deal_ids: Iterable[int]) -> dict[int, Task]:
    wanted = set(deal_ids)
    if not wanted:
        return {}
    rows = ctx.db.scalars(
        select(Task).where(
            Task.workspace_id == ctx.workspace.id,
            Task.deal_id.in_(wanted),
            Task.is_next_step.is_(True),
            Task.status == "open",
        )
    ).all()
    return {t.deal_id: t for t in rows if t.deal_id is not None}


def present_deals(ctx: Ctx, deals: Sequence[Deal]) -> list[s.DealOut]:
    if not deals:
        return []
    stages = {
        st.id: st
        for st in ctx.db.scalars(select(Stage).where(Stage.workspace_id == ctx.workspace.id))
    }
    steps = open_next_steps(ctx, (d.id for d in deals))
    users = user_refs(ctx, [d.owner_id for d in deals] + [t.assignee_id for t in steps.values()])
    companies = company_refs(ctx, (d.company_id for d in deals))
    contacts = contact_refs(ctx, (d.contact_id for d in deals))
    today = ctx.today
    out: list[s.DealOut] = []
    for d in deals:
        stage = stages[d.stage_id]
        step = steps.get(d.id)
        attention = assess(
            DealSnapshot(
                status=d.status,
                rot_days=stage.rot_days,
                stage_entered_on=local_date(d.stage_entered_at, ctx.tz),
                last_activity_on=local_date(d.last_activity_at, ctx.tz),
                expected_close_date=d.expected_close_date,
                next_step_due=step.due_date if step else None,
            ),
            today,
        )
        out.append(
            s.DealOut(
                id=d.id,
                title=d.title,
                value_cents=d.value_cents,
                weighted_cents=weighted_cents(
                    d.value_cents,
                    stage.probability if d.status == "open" else (100 if d.status == "won" else 0),
                ),
                status=d.status,
                stage=s.StageRef.model_validate(stage),
                company=companies.get(d.company_id) if d.company_id else None,
                contact=contacts.get(d.contact_id) if d.contact_id else None,
                owner=users[d.owner_id],
                expected_close_date=d.expected_close_date,
                source=d.source,
                lost_reason=d.lost_reason,
                lost_note=d.lost_note,
                closed_at=d.closed_at,
                stage_entered_at=d.stage_entered_at,
                last_activity_at=d.last_activity_at,
                created_at=d.created_at,
                next_step=(
                    s.NextStepOut(
                        id=step.id,
                        title=step.title,
                        due_date=step.due_date,
                        assignee=users[step.assignee_id],
                    )
                    if step
                    else None
                ),
                attention=s.AttentionOut(
                    flags=[f.value for f in attention.flags],
                    days_in_stage=attention.days_in_stage,
                    days_since_activity=attention.days_since_activity,
                ),
            )
        )
    return out


def present_tasks(ctx: Ctx, tasks: Sequence[Task]) -> list[s.TaskOut]:
    users = user_refs(ctx, (t.assignee_id for t in tasks))
    deals = deal_refs(ctx, (t.deal_id for t in tasks))
    contacts = contact_refs(ctx, (t.contact_id for t in tasks))
    today = ctx.today
    return [
        s.TaskOut(
            id=t.id,
            title=t.title,
            due_date=t.due_date,
            status=t.status,
            is_next_step=t.is_next_step,
            deal=deals.get(t.deal_id) if t.deal_id else None,
            contact=contacts.get(t.contact_id) if t.contact_id else None,
            assignee=users[t.assignee_id],
            completed_at=t.completed_at,
            overdue=t.status == "open" and t.due_date < today,
            due_today=t.status == "open" and t.due_date == today,
        )
        for t in tasks
    ]


def _open_deal_counts(
    ctx: Ctx, column: InstrumentedAttribute[int | None], ids: set[int]
) -> dict[int, tuple[int, int]]:
    """Open deal count and value per contact or company (``column`` picks which)."""
    if not ids:
        return {}
    rows = ctx.db.execute(
        select(column, func.count(), func.coalesce(func.sum(Deal.value_cents), 0))
        .where(Deal.workspace_id == ctx.workspace.id, Deal.status == "open", column.in_(ids))
        .group_by(column)
    ).all()
    return {r[0]: (r[1], int(r[2])) for r in rows if r[0] is not None}


def present_contacts(ctx: Ctx, contacts: Sequence[Contact]) -> list[s.ContactOut]:
    companies = company_refs(ctx, (c.company_id for c in contacts))
    users = user_refs(ctx, (c.owner_id for c in contacts))
    counts = _open_deal_counts(ctx, Deal.contact_id, {c.id for c in contacts})
    return [
        s.ContactOut(
            id=c.id,
            first_name=c.first_name,
            last_name=c.last_name,
            full_name=full_name(c),
            email=c.email,
            phone=c.phone,
            title=c.title,
            notes=c.notes,
            company=companies.get(c.company_id) if c.company_id else None,
            owner=users.get(c.owner_id) if c.owner_id else None,
            open_deal_count=counts.get(c.id, (0, 0))[0],
            created_at=c.created_at,
        )
        for c in contacts
    ]


def present_companies(ctx: Ctx, companies: Sequence[Company]) -> list[s.CompanyOut]:
    ids = {c.id for c in companies}
    users = user_refs(ctx, (c.owner_id for c in companies))
    deals = _open_deal_counts(ctx, Deal.company_id, ids)
    contact_counts: dict[int, int] = {}
    if ids:
        contact_counts = {
            r[0]: r[1]
            for r in ctx.db.execute(
                select(Contact.company_id, func.count())
                .where(Contact.workspace_id == ctx.workspace.id, Contact.company_id.in_(ids))
                .group_by(Contact.company_id)
            ).all()
            if r[0] is not None
        }
    return [
        s.CompanyOut(
            id=c.id,
            name=c.name,
            domain=c.domain,
            phone=c.phone,
            notes=c.notes,
            owner=users.get(c.owner_id) if c.owner_id else None,
            contact_count=contact_counts.get(c.id, 0),
            open_deal_count=deals.get(c.id, (0, 0))[0],
            open_cents=deals.get(c.id, (0, 0))[1],
            created_at=c.created_at,
        )
        for c in companies
    ]


def present_activities(ctx: Ctx, activities: Sequence[Activity]) -> list[s.ActivityOut]:
    users = user_refs(ctx, (a.user_id for a in activities))
    deals = deal_refs(ctx, (a.deal_id for a in activities))
    contacts = contact_refs(ctx, (a.contact_id for a in activities))
    companies = company_refs(ctx, (a.company_id for a in activities))
    return [
        s.ActivityOut(
            id=a.id,
            kind=a.kind,
            body=a.body,
            occurred_at=a.occurred_at,
            deal=deals.get(a.deal_id) if a.deal_id else None,
            contact=contacts.get(a.contact_id) if a.contact_id else None,
            company=companies.get(a.company_id) if a.company_id else None,
            user=users.get(a.user_id) if a.user_id else None,
        )
        for a in activities
    ]
