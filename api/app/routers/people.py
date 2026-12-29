from typing import Annotated

from fastapi import APIRouter, Query

from app import schemas as s
from app.deps import CtxDep
from app.services import people
from app.services.lookup import get_company, get_contact
from app.services.present import present_companies, present_contacts

router = APIRouter(tags=["people"])

Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/companies", response_model=s.Page[s.CompanyOut])
def list_companies(
    ctx: CtxDep, q: str | None = None, limit: Limit = 50, offset: Offset = 0
) -> s.Page[s.CompanyOut]:
    rows, total = people.list_companies(ctx, q, limit, offset)
    return s.Page(items=present_companies(ctx, rows), total=total)


@router.post("/companies", response_model=s.CompanyOut, status_code=201)
def create_company(data: s.CompanyIn, ctx: CtxDep) -> s.CompanyOut:
    return present_companies(ctx, [people.create_company(ctx, data)])[0]


@router.get("/companies/{company_id}", response_model=s.CompanyOut, summary="Get Company")
def get_company_route(company_id: int, ctx: CtxDep) -> s.CompanyOut:
    return present_companies(ctx, [get_company(ctx, company_id)])[0]


@router.patch("/companies/{company_id}", response_model=s.CompanyOut)
def update_company(company_id: int, data: s.CompanyUpdate, ctx: CtxDep) -> s.CompanyOut:
    return present_companies(ctx, [people.update_company(ctx, company_id, data)])[0]


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(company_id: int, ctx: CtxDep) -> None:
    """Admins only. Contacts and deals stay, without the company."""
    people.delete_company(ctx, company_id)


@router.get("/contacts", response_model=s.Page[s.ContactOut])
def list_contacts(
    ctx: CtxDep,
    q: str | None = None,
    company_id: int | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> s.Page[s.ContactOut]:
    rows, total = people.list_contacts(ctx, q, company_id, limit, offset)
    return s.Page(items=present_contacts(ctx, rows), total=total)


@router.get("/contacts/duplicates", response_model=list[s.DuplicateOut])
def contact_duplicates(ctx: CtxDep) -> list[s.DuplicateOut]:
    """Likely duplicates: same phone, same email ignoring case/+tags/Gmail dots, or the same
    full name at the same company."""
    return people.duplicates(ctx)


@router.post("/contacts", response_model=s.ContactOut, status_code=201)
def create_contact(data: s.ContactIn, ctx: CtxDep) -> s.ContactOut:
    return present_contacts(ctx, [people.create_contact(ctx, data)])[0]


@router.get("/contacts/{contact_id}", response_model=s.ContactOut, summary="Get Contact")
def get_contact_route(contact_id: int, ctx: CtxDep) -> s.ContactOut:
    return present_contacts(ctx, [get_contact(ctx, contact_id)])[0]


@router.patch("/contacts/{contact_id}", response_model=s.ContactOut)
def update_contact(contact_id: int, data: s.ContactUpdate, ctx: CtxDep) -> s.ContactOut:
    return present_contacts(ctx, [people.update_contact(ctx, contact_id, data)])[0]


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(contact_id: int, ctx: CtxDep) -> None:
    people.delete_contact(ctx, contact_id)


@router.post("/contacts/{contact_id}/merge", response_model=s.ContactOut)
def merge_contacts(contact_id: int, data: s.MergeIn, ctx: CtxDep) -> s.ContactOut:
    """Admins only. Fold ``other_id`` into this contact and delete it."""
    return present_contacts(ctx, [people.merge_contacts(ctx, contact_id, data.other_id)])[0]
