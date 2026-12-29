"""Tasks and next steps. Completing a deal's next step can schedule the one after it in the same
transaction, so a deal never has to sit without a plan."""

from sqlalchemy import select

from app import schemas as s
from app.deps import Ctx
from app.domain import pipeline
from app.errors import Conflict, Forbidden, Invalid
from app.models import Deal, Task
from app.services.activities import log_system, warm
from app.services.deals import add_next_step
from app.services.lookup import get_active_user, get_contact, get_deal, get_task


def _can_touch(ctx: Ctx, task: Task, deal: Deal | None) -> bool:
    return (
        ctx.is_admin
        or task.assignee_id == ctx.user.id
        or task.created_by == ctx.user.id
        or (deal is not None and deal.owner_id == ctx.user.id)
    )


def _require_touch(ctx: Ctx, task: Task, deal: Deal | None) -> None:
    if not _can_touch(ctx, task, deal):
        raise Forbidden("Only the assignee, the creator, the deal owner or an admin can do that")


def list_tasks(
    ctx: Ctx,
    *,
    mine: bool,
    status: str,
    deal_id: int | None,
    contact_id: int | None,
    limit: int,
) -> list[Task]:
    stmt = select(Task).where(Task.workspace_id == ctx.workspace.id)
    if mine:
        stmt = stmt.where(Task.assignee_id == ctx.user.id)
    if status != "all":
        stmt = stmt.where(Task.status == status)
    if deal_id is not None:
        stmt = stmt.where(Task.deal_id == deal_id)
    if contact_id is not None:
        stmt = stmt.where(Task.contact_id == contact_id)
    order = (
        (Task.due_date, Task.id)
        if status == "open"
        else (Task.completed_at.desc().nulls_first(), Task.due_date, Task.id)
    )
    return list(ctx.db.scalars(stmt.order_by(*order).limit(limit)))


def _next_step_exists(ctx: Ctx, deal_id: int) -> bool:
    return (
        ctx.db.scalar(
            select(Task.id).where(
                Task.deal_id == deal_id, Task.is_next_step.is_(True), Task.status == "open"
            )
        )
        is not None
    )


def create_task(ctx: Ctx, data: s.TaskIn) -> Task:
    pipeline.check_next_step_due(data.due_date, ctx.today)
    deal = get_deal(ctx, data.deal_id, lock=True) if data.deal_id is not None else None
    if data.is_next_step:
        if deal is None:
            raise Invalid("A next step belongs to a deal", code="next_step_needs_deal")
        if deal.status != "open":
            raise Conflict("Closed deals don't take next steps", code="deal_not_open")
        if _next_step_exists(ctx, deal.id):
            raise Conflict(
                "This deal already has an open next step; complete or edit it",
                code="next_step_exists",
            )
    contact_id = data.contact_id
    if contact_id is not None:
        get_contact(ctx, contact_id)
    elif deal is not None:
        contact_id = deal.contact_id
    assignee_id = (
        get_active_user(ctx, data.assignee_id, "assignee_id").id
        if data.assignee_id
        else (deal.owner_id if deal is not None and data.is_next_step else ctx.user.id)
    )
    task = Task(
        workspace_id=ctx.workspace.id,
        title=data.title,
        due_date=data.due_date,
        is_next_step=data.is_next_step,
        deal_id=deal.id if deal else None,
        contact_id=contact_id,
        assignee_id=assignee_id,
        created_by=ctx.user.id,
    )
    ctx.db.add(task)
    ctx.db.commit()
    return task


def _task_and_deal(ctx: Ctx, task_id: int) -> tuple[Task, Deal | None]:
    # Lock order is always deal, then task, to avoid deadlocks with deal transitions.
    task = get_task(ctx, task_id)
    deal = get_deal(ctx, task.deal_id, lock=True) if task.deal_id is not None else None
    task = get_task(ctx, task_id, lock=True)
    return task, deal


def update_task(ctx: Ctx, task_id: int, data: s.TaskUpdate) -> Task:
    task, deal = _task_and_deal(ctx, task_id)
    _require_touch(ctx, task, deal)
    if task.status != "open":
        raise Conflict("Reopen the task before editing it", code="task_not_open")
    fields = data.model_dump(exclude_unset=True)
    if fields.get("due_date") is not None and fields["due_date"] != task.due_date:
        pipeline.check_next_step_due(fields["due_date"], ctx.today)
    if fields.get("assignee_id") is not None:
        get_active_user(ctx, fields["assignee_id"], "assignee_id")
    for key, value in fields.items():
        if value is not None:
            setattr(task, key, value)
    ctx.db.commit()
    return task


def complete_task(ctx: Ctx, task_id: int, data: s.CompleteIn) -> tuple[Task, Task | None]:
    task, deal = _task_and_deal(ctx, task_id)
    _require_touch(ctx, task, deal)
    if task.status != "open":
        raise Conflict("This task is already closed", code="task_not_open")
    if data.next_step is not None:
        if deal is None:
            raise Invalid("Only deal tasks can schedule a next step", code="next_step_needs_deal")
        if deal.status != "open":
            raise Conflict("Closed deals don't take next steps", code="deal_not_open")
    task.status = "done"
    task.completed_at = ctx.now
    task.completed_by = ctx.user.id
    follow_up: Task | None = None
    if deal is not None:
        warm(deal, ctx.now)
        log_system(ctx, f"Done: {task.title}", deal_id=deal.id, contact_id=task.contact_id)
        ctx.db.flush()  # releases the one-open-next-step slot before taking it again
        if data.next_step is not None:
            if _next_step_exists(ctx, deal.id):
                raise Conflict("This deal already has an open next step", code="next_step_exists")
            follow_up = add_next_step(ctx, deal, data.next_step)
    ctx.db.commit()
    return task, follow_up


def reopen_task(ctx: Ctx, task_id: int) -> Task:
    task, deal = _task_and_deal(ctx, task_id)
    _require_touch(ctx, task, deal)
    if task.status == "open":
        return task
    if deal is not None and task.is_next_step:
        if deal.status != "open":
            raise Conflict("Reopen the deal first", code="deal_not_open")
        if _next_step_exists(ctx, deal.id):
            raise Conflict("The deal already has another open next step", code="next_step_exists")
    task.status = "open"
    task.completed_at = None
    task.completed_by = None
    ctx.db.commit()
    return task


def delete_task(ctx: Ctx, task_id: int) -> None:
    task, deal = _task_and_deal(ctx, task_id)
    _require_touch(ctx, task, deal)
    ctx.db.delete(task)
    ctx.db.commit()
