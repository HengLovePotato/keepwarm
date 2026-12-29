"""The public web form. Each enquiry becomes (or warms) a deal and lands with a teammate.

New leads go round-robin through the active teammates who are "in rotation". The workspace row
is locked while a lead is assigned, so simultaneous submissions are spread evenly instead of all
landing on the same person."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import schemas as s
from app.clock import Clock
from app.domain.contacts import clean_email
from app.domain.leads import next_assignee, split_name
from app.domain.timeutil import local_date
from app.errors import NotFound
from app.models import Activity, Company, Contact, Deal, DealEvent, Stage, Task, User, Workspace


def _workspace(db: Session, slug: str, *, lock: bool = False) -> Workspace:
    stmt = select(Workspace).where(Workspace.slug == slug, Workspace.form_enabled.is_(True))
    if lock:
        stmt = stmt.with_for_update()
    workspace = db.scalars(stmt).one_or_none()
    if workspace is None:
        raise NotFound("Form")
    return workspace


def public_form(db: Session, slug: str) -> s.PublicFormOut:
    workspace = _workspace(db, slug)
    return s.PublicFormOut(workspace_name=workspace.name, intro=workspace.form_intro)


def _pick_assignee(db: Session, workspace: Workspace) -> int:
    in_rotation = list(
        db.scalars(
            select(User.id).where(
                User.workspace_id == workspace.id,
                User.active.is_(True),
                User.in_lead_rotation.is_(True),
            )
        )
    )
    chosen = next_assignee(in_rotation, workspace.lead_cursor)
    if chosen is None:  # nobody in rotation: the longest-standing owner takes it
        chosen = db.scalars(
            select(User.id)
            .where(User.workspace_id == workspace.id, User.role == "owner", User.active.is_(True))
            .order_by(User.id)
        ).first()
        if chosen is None:
            raise NotFound("Form")
        return chosen
    workspace.lead_cursor = chosen
    return chosen


def submit_lead(db: Session, clock: Clock, slug: str, data: s.LeadIn) -> None:
    if data.website:  # honeypot filled: quietly accept and drop it
        _workspace(db, slug)
        return
    workspace = _workspace(db, slug, lock=True)
    now = clock.now()
    today = local_date(now, workspace.timezone)
    ws = workspace.id
    email = clean_email(str(data.email))
    first, last = split_name(data.name)

    company: Company | None = None
    if data.company:
        company = db.scalars(
            select(Company).where(
                Company.workspace_id == ws, func.lower(Company.name) == data.company.lower()
            )
        ).one_or_none()

    contact = (
        db.scalars(
            select(Contact).where(
                Contact.workspace_id == ws, func.lower(Contact.email) == email.lower()
            )
        ).one_or_none()
        if email
        else None
    )

    message = f"Web form enquiry from {data.name}"
    if data.message:
        message += f":\n\n{data.message}"

    if contact is not None:
        open_deal = db.scalars(
            select(Deal)
            .where(Deal.workspace_id == ws, Deal.contact_id == contact.id, Deal.status == "open")
            .order_by(Deal.created_at.desc())
            .with_for_update()
        ).first()
        if open_deal is not None:
            # A returning contact with a live deal: warm that deal instead of opening another.
            open_deal.last_activity_at = max(open_deal.last_activity_at, now)
            db.add(
                Activity(
                    workspace_id=ws,
                    kind="note",
                    body=message,
                    occurred_at=now,
                    deal_id=open_deal.id,
                    contact_id=contact.id,
                    company_id=open_deal.company_id,
                )
            )
            has_step = db.scalar(
                select(Task.id).where(
                    Task.deal_id == open_deal.id,
                    Task.is_next_step.is_(True),
                    Task.status == "open",
                )
            )
            db.add(
                Task(
                    workspace_id=ws,
                    title=f"Reply to {first}'s new web enquiry",
                    due_date=today,
                    is_next_step=has_step is None,
                    deal_id=open_deal.id,
                    contact_id=contact.id,
                    assignee_id=open_deal.owner_id,
                )
            )
            db.commit()
            return

    if company is None and data.company:
        company = Company(workspace_id=ws, name=data.company[:160], created_at=now, updated_at=now)
        db.add(company)
        db.flush()
    if contact is None:
        contact = Contact(
            workspace_id=ws,
            first_name=first[:80],
            last_name=last[:80],
            email=email,
            phone=data.phone,
            company_id=company.id if company else None,
            created_at=now,
            updated_at=now,
        )
        db.add(contact)
        db.flush()
    assignee_id = _pick_assignee(db, workspace)
    if contact.owner_id is None:
        contact.owner_id = assignee_id
    if company is not None and company.owner_id is None:
        company.owner_id = assignee_id
    first_stage = db.scalars(
        select(Stage).where(Stage.workspace_id == ws).order_by(Stage.position)
    ).first()
    if first_stage is None:
        raise NotFound("Form")
    deal = Deal(
        workspace_id=ws,
        title=f"{company.name if company else data.name}: web enquiry",
        company_id=company.id if company else contact.company_id,
        contact_id=contact.id,
        owner_id=assignee_id,
        stage_id=first_stage.id,
        status="open",
        value_cents=0,
        source="web_form",
        stage_entered_at=now,
        last_activity_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(deal)
    db.flush()
    db.add(
        DealEvent(
            workspace_id=ws, deal_id=deal.id, kind="created", to_stage_id=first_stage.id, at=now
        )
    )
    db.add(
        Activity(
            workspace_id=ws,
            kind="note",
            body=message,
            occurred_at=now,
            deal_id=deal.id,
            contact_id=contact.id,
            company_id=deal.company_id,
        )
    )
    assignee = db.get_one(User, assignee_id)
    db.add(
        Activity(
            workspace_id=ws,
            kind="system",
            body=f"New lead from the web form, assigned to {assignee.name}",
            occurred_at=now,
            deal_id=deal.id,
        )
    )
    db.add(
        Task(
            workspace_id=ws,
            title=f"Reply to {first}'s web enquiry",
            due_date=today,
            is_next_step=True,
            deal_id=deal.id,
            contact_id=contact.id,
            assignee_id=assignee_id,
        )
    )
    db.commit()
