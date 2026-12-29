from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app import schemas as s
from app.deps import CtxDep
from app.services import activities, tasks
from app.services.present import present_activities, present_tasks

router = APIRouter()


@router.get("/activities", response_model=list[s.ActivityOut], tags=["activities"])
def list_activities(
    ctx: CtxDep,
    deal_id: int | None = None,
    contact_id: int | None = None,
    company_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[s.ActivityOut]:
    rows = activities.list_activities(ctx, deal_id, contact_id, company_id, limit)
    return present_activities(ctx, rows)


@router.post("/activities", response_model=s.ActivityOut, status_code=201, tags=["activities"])
def create_activity(data: s.ActivityIn, ctx: CtxDep) -> s.ActivityOut:
    """Log a call, email, meeting or note. On a deal it resets the staleness clock."""
    return present_activities(ctx, [activities.create_activity(ctx, data)])[0]


@router.delete("/activities/{activity_id}", status_code=204, tags=["activities"])
def delete_activity(activity_id: int, ctx: CtxDep) -> None:
    activities.delete_activity(ctx, activity_id)


@router.get("/tasks", response_model=list[s.TaskOut], tags=["tasks"])
def list_tasks(
    ctx: CtxDep,
    scope: Literal["mine", "all"] = "mine",
    status: Literal["open", "done", "cancelled", "all"] = "open",
    deal_id: int | None = None,
    contact_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[s.TaskOut]:
    rows = tasks.list_tasks(
        ctx,
        mine=scope == "mine",
        status=status,
        deal_id=deal_id,
        contact_id=contact_id,
        limit=limit,
    )
    return present_tasks(ctx, rows)


@router.post("/tasks", response_model=s.TaskOut, status_code=201, tags=["tasks"])
def create_task(data: s.TaskIn, ctx: CtxDep) -> s.TaskOut:
    """With ``is_next_step`` the task becomes the deal's one open next step (409 if it already
    has one)."""
    return present_tasks(ctx, [tasks.create_task(ctx, data)])[0]


@router.patch("/tasks/{task_id}", response_model=s.TaskOut, tags=["tasks"])
def update_task(task_id: int, data: s.TaskUpdate, ctx: CtxDep) -> s.TaskOut:
    return present_tasks(ctx, [tasks.update_task(ctx, task_id, data)])[0]


@router.post("/tasks/{task_id}/complete", response_model=s.CompleteOut, tags=["tasks"])
def complete_task(task_id: int, data: s.CompleteIn, ctx: CtxDep) -> s.CompleteOut:
    """Mark done. For a deal task, ``next_step`` schedules the deal's next step atomically."""
    done, follow_up = tasks.complete_task(ctx, task_id, data)
    presented = present_tasks(ctx, [done] + ([follow_up] if follow_up else []))
    return s.CompleteOut(task=presented[0], next_step=presented[1] if follow_up else None)


@router.post("/tasks/{task_id}/reopen", response_model=s.TaskOut, tags=["tasks"])
def reopen_task(task_id: int, ctx: CtxDep) -> s.TaskOut:
    return present_tasks(ctx, [tasks.reopen_task(ctx, task_id)])[0]


@router.delete("/tasks/{task_id}", status_code=204, tags=["tasks"])
def delete_task(task_id: int, ctx: CtxDep) -> None:
    tasks.delete_task(ctx, task_id)
