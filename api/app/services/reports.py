"""Forecast, performance and the dashboard, built on the pure maths in ``app.domain.forecast``."""

from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select

from app import schemas as s
from app.deps import Ctx
from app.domain import forecast as fc
from app.domain.timeutil import local_date
from app.models import Deal, DealEvent, Stage, Task
from app.services.deals import needs_attention
from app.services.lookup import stages_in_order
from app.services.present import present_tasks, user_refs


def _stage_probabilities(ctx: Ctx) -> dict[int, int]:
    return {
        st.id: st.probability
        for st in ctx.db.scalars(select(Stage).where(Stage.workspace_id == ctx.workspace.id))
    }


def _open_deals(ctx: Ctx) -> list[fc.OpenDeal]:
    probabilities = _stage_probabilities(ctx)
    return [
        fc.OpenDeal(d.value_cents, probabilities[d.stage_id], d.expected_close_date, d.owner_id)
        for d in ctx.db.scalars(
            select(Deal).where(Deal.workspace_id == ctx.workspace.id, Deal.status == "open")
        )
    ]


def _closed_since(ctx: Ctx, days: int) -> list[fc.ClosedDeal]:
    since = ctx.now - timedelta(days=days)
    return [
        fc.ClosedDeal(
            status=d.status,
            value_cents=d.value_cents,
            created_on=local_date(d.created_at, ctx.tz),
            closed_on=local_date(d.closed_at or ctx.now, ctx.tz),
            owner_id=d.owner_id,
            lost_reason=d.lost_reason,
        )
        for d in ctx.db.scalars(
            select(Deal).where(
                Deal.workspace_id == ctx.workspace.id,
                Deal.status != "open",
                Deal.closed_at >= since,
            )
        )
    ]


def forecast(ctx: Ctx, months: int) -> s.ForecastOut:
    # Won deals from the start of this month onwards are enough for the horizon.
    result = fc.build_forecast(_open_deals(ctx), _closed_since(ctx, 31), ctx.today, months)
    names = user_refs(ctx, result.by_owner.keys())
    by_owner = sorted(
        (
            s.OwnerForecast(owner=names[uid], **totals)
            for uid, totals in result.by_owner.items()
            if uid in names
        ),
        key=lambda o: (-o.weighted_cents, o.owner.name),
    )
    return s.ForecastOut(
        currency=ctx.workspace.currency,
        months=[s.MonthOut(**vars(b)) for b in result.months],
        unscheduled_count=result.unscheduled_count,
        unscheduled_cents=result.unscheduled_cents,
        unscheduled_weighted_cents=result.unscheduled_weighted_cents,
        by_owner=by_owner,
    )


def performance(ctx: Ctx, days: int) -> s.PerformanceOut:
    closed = _closed_since(ctx, days)
    overall = fc.performance(closed)

    # Funnel: deals created in the window, and the furthest stage each one reached.
    stages = stages_in_order(ctx)
    index = {st.id: i for i, st in enumerate(stages)}
    since = ctx.now - timedelta(days=days)
    cohort = list(
        ctx.db.scalars(
            select(Deal).where(Deal.workspace_id == ctx.workspace.id, Deal.created_at >= since)
        )
    )
    furthest: dict[int, int] = {d.id: index.get(d.stage_id, 0) for d in cohort}
    if cohort:
        for event in ctx.db.scalars(
            select(DealEvent).where(
                DealEvent.workspace_id == ctx.workspace.id,
                DealEvent.deal_id.in_(furthest.keys()),
                DealEvent.to_stage_id.is_not(None),
            )
        ):
            pos = index.get(event.to_stage_id or 0)
            if pos is not None:
                furthest[event.deal_id] = max(furthest[event.deal_id], pos)
    positions: list[int | None] = [None if d.status == "won" else furthest[d.id] for d in cohort]
    reached = fc.funnel(positions, len(stages))
    rates = fc.conversion(reached)

    per_owner: dict[int, list[fc.ClosedDeal]] = defaultdict(list)
    for deal in closed:
        per_owner[deal.owner_id].append(deal)
    names = user_refs(ctx, per_owner.keys())
    by_owner = []
    for uid, deals in per_owner.items():
        p = fc.performance(deals)
        by_owner.append(
            s.OwnerPerformance(
                owner=names[uid],
                won_count=p.won_count,
                lost_count=p.lost_count,
                win_rate=p.win_rate,
                won_cents=p.won_cents,
            )
        )
    by_owner.sort(key=lambda o: (-o.won_cents, o.owner.name))
    return s.PerformanceOut(
        currency=ctx.workspace.currency,
        days=days,
        since=local_date(since, ctx.tz),
        won_count=overall.won_count,
        lost_count=overall.lost_count,
        win_rate=overall.win_rate,
        won_cents=overall.won_cents,
        average_won_cents=overall.average_won_cents,
        average_cycle_days=overall.average_cycle_days,
        lost_reasons=overall.lost_reasons,
        funnel=[
            s.FunnelStep(
                stage=s.Ref(id=st.id, name=st.name), reached=reached[i], conversion_to_next=rates[i]
            )
            for i, st in enumerate(stages)
        ],
        by_owner=by_owner,
    )


def dashboard(ctx: Ctx) -> s.DashboardOut:
    today = ctx.today
    my_open = list(
        ctx.db.scalars(
            select(Task)
            .where(
                Task.workspace_id == ctx.workspace.id,
                Task.assignee_id == ctx.user.id,
                Task.status == "open",
                Task.due_date <= today,
            )
            .order_by(Task.due_date, Task.id)
        )
    )
    tasks = present_tasks(ctx, my_open)
    opened = _open_deals(ctx)
    this_month = fc.build_forecast(opened, _closed_since(ctx, 31), today, 1).months[0]
    owner_filter = None if ctx.is_admin else ctx.user.id
    return s.DashboardOut(
        today=today,
        currency=ctx.workspace.currency,
        my_overdue=[t for t in tasks if t.overdue],
        my_today=[t for t in tasks if t.due_today],
        needs_attention=needs_attention(ctx, owner_filter, 8),
        open_count=len(opened),
        open_cents=sum(d.value_cents for d in opened),
        weighted_this_month_cents=this_month.weighted_cents,
        won_this_month_cents=this_month.won_cents,
    )
