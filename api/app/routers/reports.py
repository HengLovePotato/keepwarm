from typing import Annotated

from fastapi import APIRouter, Query

from app import schemas as s
from app.deps import CtxDep
from app.services import reports

router = APIRouter(tags=["reports"])


@router.get("/dashboard", response_model=s.DashboardOut)
def dashboard(ctx: CtxDep) -> s.DashboardOut:
    """Your overdue and due-today tasks, the deals that need attention (yours, or everyone's for
    admins) and this month's numbers."""
    return reports.dashboard(ctx)


@router.get("/reports/forecast", response_model=s.ForecastOut)
def forecast(ctx: CtxDep, months: Annotated[int, Query(ge=1, le=12)] = 6) -> s.ForecastOut:
    """Open pipeline by expected close month, weighted by stage probability, next to what was
    actually won."""
    return reports.forecast(ctx, months)


@router.get("/reports/performance", response_model=s.PerformanceOut)
def performance(ctx: CtxDep, days: Annotated[int, Query(ge=7, le=365)] = 90) -> s.PerformanceOut:
    """Win rate, cycle time, lost reasons and the stage funnel for the last ``days`` days."""
    return reports.performance(ctx, days)
