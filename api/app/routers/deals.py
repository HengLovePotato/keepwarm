from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app import schemas as s
from app.deps import CtxDep
from app.services import deals

router = APIRouter(tags=["deals"])


@router.get("/pipeline", response_model=s.BoardOut)
def pipeline_board(ctx: CtxDep, owner_id: int | None = None) -> s.BoardOut:
    """Open deals by stage with totals; deals carrying warnings sort to the top of a column."""
    return deals.board(ctx, owner_id)


@router.get("/deals/attention", response_model=list[s.DealOut])
def deals_needing_attention(
    ctx: CtxDep,
    owner_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[s.DealOut]:
    """Open deals with no next step, an overdue next step, no activity for longer than their
    stage allows, or a close date in the past, most urgent first."""
    return deals.needs_attention(ctx, owner_id, limit)


@router.get("/deals", response_model=s.Page[s.DealOut])
def list_deals(
    ctx: CtxDep,
    status: Literal["open", "won", "lost"] | None = None,
    stage_id: int | None = None,
    owner_id: int | None = None,
    company_id: int | None = None,
    contact_id: int | None = None,
    q: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> s.Page[s.DealOut]:
    items, total = deals.list_deals(
        ctx,
        status=status,
        stage_id=stage_id,
        owner_id=owner_id,
        company_id=company_id,
        contact_id=contact_id,
        q=q,
        limit=limit,
        offset=offset,
    )
    return s.Page(items=items, total=total)


@router.post("/deals", response_model=s.DealDetail, status_code=201)
def create_deal(data: s.DealIn, ctx: CtxDep) -> s.DealDetail:
    return deals.detail(ctx, deals.create_deal(ctx, data).id)


@router.get("/deals/{deal_id}", response_model=s.DealDetail)
def get_deal(deal_id: int, ctx: CtxDep) -> s.DealDetail:
    return deals.detail(ctx, deal_id)


@router.patch("/deals/{deal_id}", response_model=s.DealDetail)
def update_deal(deal_id: int, data: s.DealUpdate, ctx: CtxDep) -> s.DealDetail:
    return deals.detail(ctx, deals.update_deal(ctx, deal_id, data).id)


@router.post("/deals/{deal_id}/move", response_model=s.DealDetail)
def move_deal(deal_id: int, data: s.MoveIn, ctx: CtxDep) -> s.DealDetail:
    return deals.detail(ctx, deals.move_deal(ctx, deal_id, data.stage_id).id)


@router.post("/deals/{deal_id}/win", response_model=s.DealDetail)
def win_deal(deal_id: int, ctx: CtxDep) -> s.DealDetail:
    """Open -> won. Needs a value above zero; the open next step is cancelled."""
    return deals.detail(ctx, deals.win_deal(ctx, deal_id).id)


@router.post("/deals/{deal_id}/lose", response_model=s.DealDetail)
def lose_deal(deal_id: int, data: s.LoseIn, ctx: CtxDep) -> s.DealDetail:
    """Open -> lost, with a reason; the open next step is cancelled."""
    return deals.detail(ctx, deals.lose_deal(ctx, deal_id, data).id)


@router.post("/deals/{deal_id}/reopen", response_model=s.DealDetail)
def reopen_deal(deal_id: int, data: s.ReopenIn, ctx: CtxDep) -> s.DealDetail:
    """Won/lost -> open in the stage it left, with a new next step."""
    return deals.detail(ctx, deals.reopen_deal(ctx, deal_id, data).id)


@router.delete("/deals/{deal_id}", status_code=204)
def delete_deal(deal_id: int, ctx: CtxDep) -> None:
    deals.delete_deal(ctx, deal_id)
