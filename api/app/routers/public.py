from fastapi import APIRouter

from app import schemas as s
from app.deps import ClockDep, Db
from app.services import leads

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/forms/{slug}", response_model=s.PublicFormOut, summary="Public form details")
def get_form(slug: str, db: Db) -> s.PublicFormOut:
    return leads.public_form(db, slug)


@router.post("/forms/{slug}/leads", response_model=s.LeadAccepted, status_code=202)
def submit_lead(slug: str, data: s.LeadIn, db: Db, clock: ClockDep) -> s.LeadAccepted:
    """No sign-in. Creates the contact, company and a deal in the first stage with a "reply"
    next step, assigned round-robin; a returning contact's open deal is warmed instead."""
    leads.submit_lead(db, clock, slug, data)
    return s.LeadAccepted()
