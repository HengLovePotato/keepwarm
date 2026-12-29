"""Companies, contacts, duplicate detection and merging."""

from sqlalchemy import delete, func, or_, select, update

from app import schemas as s
from app.deps import Ctx
from app.domain.contacts import ContactKeys, clean_email, find_duplicates
from app.errors import Conflict, Invalid
from app.models import Activity, Company, Contact, Deal, Task
from app.services.activities import log_system
from app.services.lookup import get_active_user, get_company, get_contact
from app.services.present import full_name, present_contacts

# ---------------------------------------------------------------- companies


def list_companies(ctx: Ctx, q: str | None, limit: int, offset: int) -> tuple[list[Company], int]:
    stmt = select(Company).where(Company.workspace_id == ctx.workspace.id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Company.name.ilike(like), Company.domain.ilike(like)))
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = ctx.db.scalars(stmt.order_by(func.lower(Company.name)).limit(limit).offset(offset))
    return list(rows), total


def _check_company_unique(ctx: Ctx, name: str | None, domain: str | None, skip: int | None) -> None:
    if name:
        clash = ctx.db.scalar(
            select(Company.id).where(
                Company.workspace_id == ctx.workspace.id,
                func.lower(Company.name) == name.lower(),
                Company.id != (skip or 0),
            )
        )
        if clash:
            raise Conflict(
                "A company with this name already exists",
                code="company_name_taken",
                details={"existing_id": clash},
            )
    if domain:
        clash = ctx.db.scalar(
            select(Company.id).where(
                Company.workspace_id == ctx.workspace.id,
                func.lower(Company.domain) == domain.lower(),
                Company.id != (skip or 0),
            )
        )
        if clash:
            raise Conflict(
                "Another company already uses this domain",
                code="company_domain_taken",
                details={"existing_id": clash},
            )


def create_company(ctx: Ctx, data: s.CompanyIn) -> Company:
    _check_company_unique(ctx, data.name, data.domain, None)
    owner_id = get_active_user(ctx, data.owner_id).id if data.owner_id else ctx.user.id
    company = Company(
        workspace_id=ctx.workspace.id,
        name=data.name,
        domain=data.domain,
        phone=data.phone,
        notes=data.notes,
        owner_id=owner_id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(company)
    ctx.db.commit()
    return company


def update_company(ctx: Ctx, company_id: int, data: s.CompanyUpdate) -> Company:
    company = get_company(ctx, company_id, lock=True)
    fields = data.model_dump(exclude_unset=True)
    if fields.get("name") is None:
        fields.pop("name", None)
    _check_company_unique(ctx, fields.get("name"), fields.get("domain"), company.id)
    if fields.get("owner_id") is not None:
        get_active_user(ctx, fields["owner_id"])
    for key, value in fields.items():
        setattr(company, key, value)
    company.updated_at = ctx.now
    ctx.db.commit()
    return company


def _drop_orphan_activities(ctx: Ctx) -> None:
    """Activities whose deal, contact and company are all gone have nothing left to describe."""
    ctx.db.execute(
        delete(Activity).where(
            Activity.workspace_id == ctx.workspace.id,
            Activity.deal_id.is_(None),
            Activity.contact_id.is_(None),
            Activity.company_id.is_(None),
        )
    )


def delete_company(ctx: Ctx, company_id: int) -> None:
    ctx.require_admin()
    company = get_company(ctx, company_id, lock=True)
    # Activities only about this company would lose their subject: remove them first.
    ctx.db.execute(
        delete(Activity).where(
            Activity.workspace_id == ctx.workspace.id,
            Activity.company_id == company.id,
            Activity.deal_id.is_(None),
            Activity.contact_id.is_(None),
        )
    )
    ctx.db.delete(company)
    ctx.db.flush()
    _drop_orphan_activities(ctx)
    ctx.db.commit()


# ---------------------------------------------------------------- contacts


def list_contacts(
    ctx: Ctx, q: str | None, company_id: int | None, limit: int, offset: int
) -> tuple[list[Contact], int]:
    stmt = select(Contact).where(Contact.workspace_id == ctx.workspace.id)
    if company_id is not None:
        stmt = stmt.where(Contact.company_id == company_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.outerjoin(
            Company,
            (Company.id == Contact.company_id) & (Company.workspace_id == Contact.workspace_id),
        ).where(
            or_(
                (Contact.first_name + " " + Contact.last_name).ilike(like),
                Contact.email.ilike(like),
                Contact.phone.ilike(like),
                Company.name.ilike(like),
            )
        )
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = ctx.db.scalars(
        stmt.order_by(func.lower(Contact.first_name), func.lower(Contact.last_name), Contact.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total


def _check_email_free(ctx: Ctx, email: str | None, skip: int | None) -> None:
    if not email:
        return
    clash = ctx.db.scalar(
        select(Contact.id).where(
            Contact.workspace_id == ctx.workspace.id,
            func.lower(Contact.email) == email.lower(),
            Contact.id != (skip or 0),
        )
    )
    if clash:
        raise Conflict(
            "Another contact already uses this email",
            code="contact_email_taken",
            details={"existing_id": clash},
        )


def create_contact(ctx: Ctx, data: s.ContactIn) -> Contact:
    email = clean_email(data.email)
    _check_email_free(ctx, email, None)
    if data.company_id is not None:
        get_company(ctx, data.company_id)
    owner_id = get_active_user(ctx, data.owner_id).id if data.owner_id else ctx.user.id
    contact = Contact(
        workspace_id=ctx.workspace.id,
        company_id=data.company_id,
        first_name=data.first_name,
        last_name=data.last_name,
        email=email,
        phone=data.phone,
        title=data.title,
        notes=data.notes,
        owner_id=owner_id,
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(contact)
    ctx.db.commit()
    return contact


def update_contact(ctx: Ctx, contact_id: int, data: s.ContactUpdate) -> Contact:
    contact = get_contact(ctx, contact_id, lock=True)
    fields = data.model_dump(exclude_unset=True)
    for required in ("first_name", "last_name"):
        if required in fields and fields[required] is None:
            fields.pop(required)
    if "email" in fields:
        fields["email"] = clean_email(fields["email"])
        _check_email_free(ctx, fields["email"], contact.id)
    if fields.get("company_id") is not None:
        get_company(ctx, fields["company_id"])
    if fields.get("owner_id") is not None:
        get_active_user(ctx, fields["owner_id"])
    for key, value in fields.items():
        setattr(contact, key, value)
    contact.updated_at = ctx.now
    ctx.db.commit()
    return contact


def delete_contact(ctx: Ctx, contact_id: int) -> None:
    ctx.require_admin()
    contact = get_contact(ctx, contact_id, lock=True)
    ctx.db.execute(
        delete(Activity).where(
            Activity.workspace_id == ctx.workspace.id,
            Activity.contact_id == contact.id,
            Activity.deal_id.is_(None),
            Activity.company_id.is_(None),
        )
    )
    ctx.db.delete(contact)
    ctx.db.flush()
    _drop_orphan_activities(ctx)
    ctx.db.commit()


def duplicates(ctx: Ctx) -> list[s.DuplicateOut]:
    contacts = list(
        ctx.db.scalars(select(Contact).where(Contact.workspace_id == ctx.workspace.id).limit(5000))
    )
    pairs = find_duplicates(
        [
            ContactKeys(c.id, c.first_name, c.last_name, c.email, c.phone, c.company_id)
            for c in contacts
        ]
    )
    if not pairs:
        return []
    by_id = {c.id: c for c in contacts}
    wanted = {i for p in pairs for i in (p.first_id, p.second_id)}
    presented = {c.id: c for c in present_contacts(ctx, [by_id[i] for i in sorted(wanted)])}
    return [
        s.DuplicateOut(
            first=presented[p.first_id],
            second=presented[p.second_id],
            reasons=list(p.reasons),
        )
        for p in pairs
    ]


def merge_contacts(ctx: Ctx, survivor_id: int, other_id: int) -> Contact:
    """Fold ``other`` into ``survivor``: deals, activities and tasks move across, empty fields
    on the survivor are filled from the other, notes are combined, then ``other`` is deleted.

    Both rows are locked in id order, so two merges of the same pair can't deadlock and the
    second one finds the other contact gone (404) instead of half-merging."""
    ctx.require_admin()
    if survivor_id == other_id:
        raise Invalid("Pick two different contacts", code="same_contact")
    locked = {
        c.id: c
        for c in ctx.db.scalars(
            select(Contact)
            .where(
                Contact.workspace_id == ctx.workspace.id,
                Contact.id.in_([survivor_id, other_id]),
            )
            .order_by(Contact.id)
            .with_for_update()
        )
    }
    survivor = locked.get(survivor_id) or get_contact(ctx, survivor_id)
    other = locked.get(other_id) or get_contact(ctx, other_id)
    ws = ctx.workspace.id
    ctx.db.execute(
        update(Deal)
        .where(Deal.workspace_id == ws, Deal.contact_id == other.id)
        .values(contact_id=survivor.id)
    )
    ctx.db.execute(
        update(Activity)
        .where(Activity.workspace_id == ws, Activity.contact_id == other.id)
        .values(contact_id=survivor.id)
    )
    ctx.db.execute(
        update(Task)
        .where(Task.workspace_id == ws, Task.contact_id == other.id)
        .values(contact_id=survivor.id)
    )
    carried = {
        "email": other.email,
        "phone": other.phone,
        "title": other.title,
        "company_id": other.company_id,
        "owner_id": other.owner_id,
    }
    other_name = full_name(other)
    other_notes = other.notes
    ctx.db.delete(other)
    ctx.db.flush()  # frees the other contact's email before the survivor takes it
    for key, value in carried.items():
        if getattr(survivor, key) in (None, "") and value not in (None, ""):
            setattr(survivor, key, value)
    if other_notes:
        survivor.notes = f"{survivor.notes}\n\n{other_notes}" if survivor.notes else other_notes
    survivor.updated_at = ctx.now
    log_system(
        ctx,
        f"Merged contact {other_name}"
        + (f" ({carried['email']})" if carried["email"] else "")
        + " into this one",
        contact_id=survivor.id,
    )
    ctx.db.commit()
    return survivor
