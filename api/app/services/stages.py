"""Pipeline stages: probability, staleness threshold and order."""

from sqlalchemy import func, select

from app import schemas as s
from app.deps import Ctx
from app.errors import Conflict, Invalid
from app.models import Deal, Stage
from app.services.lookup import get_stage, stages_in_order


def list_stages(ctx: Ctx) -> list[s.StageOut]:
    stages = stages_in_order(ctx)
    counts = {
        row.stage_id: (row.open_count, row.deal_count)
        for row in ctx.db.execute(
            select(
                Deal.stage_id,
                func.count().filter(Deal.status == "open").label("open_count"),
                func.count().label("deal_count"),
            )
            .where(Deal.workspace_id == ctx.workspace.id)
            .group_by(Deal.stage_id)
        )
    }
    return [
        s.StageOut(
            id=st.id,
            name=st.name,
            position=st.position,
            probability=st.probability,
            rot_days=st.rot_days,
            open_count=counts.get(st.id, (0, 0))[0],
            deal_count=counts.get(st.id, (0, 0))[1],
        )
        for st in stages
    ]


def _lock_stages(ctx: Ctx) -> list[Stage]:
    return list(
        ctx.db.scalars(
            select(Stage)
            .where(Stage.workspace_id == ctx.workspace.id)
            .order_by(Stage.position)
            .with_for_update()
        )
    )


def create_stage(ctx: Ctx, data: s.StageIn) -> Stage:
    ctx.require_admin()
    stages = _lock_stages(ctx)
    if len(stages) >= 12:
        raise Invalid("A pipeline can have at most 12 stages", code="too_many_stages")
    stage = Stage(
        workspace_id=ctx.workspace.id,
        name=data.name,
        probability=data.probability,
        rot_days=data.rot_days,
        position=(stages[-1].position + 1) if stages else 0,
    )
    ctx.db.add(stage)
    ctx.db.commit()
    return stage


def update_stage(ctx: Ctx, stage_id: int, data: s.StageUpdate) -> Stage:
    ctx.require_admin()
    stage = get_stage(ctx, stage_id, lock=True)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(stage, key, value)
    ctx.db.commit()
    return stage


def reorder_stages(ctx: Ctx, ids: list[int]) -> None:
    """Set the pipeline order. ``ids`` must list every stage exactly once. The unique
    (workspace, position) constraint is deferred, so positions can be swapped in one go."""
    ctx.require_admin()
    stages = {st.id: st for st in _lock_stages(ctx)}
    if sorted(ids) != sorted(stages):
        raise Invalid("List every stage exactly once", code="bad_order")
    for position, stage_id in enumerate(ids):
        stages[stage_id].position = position
    ctx.db.commit()


def delete_stage(ctx: Ctx, stage_id: int) -> None:
    ctx.require_admin()
    stages = _lock_stages(ctx)
    stage = next((st for st in stages if st.id == stage_id), None)
    if stage is None:
        get_stage(ctx, stage_id)  # raises NotFound
        return
    if len(stages) == 1:
        raise Conflict("A pipeline needs at least one stage", code="last_stage")
    used = ctx.db.scalar(
        select(func.count()).where(Deal.workspace_id == ctx.workspace.id, Deal.stage_id == stage_id)
    )
    if used:
        raise Conflict(
            f"{used} deals are in this stage (open or closed). Move them first.",
            code="stage_in_use",
            details={"deal_count": used},
        )
    ctx.db.delete(stage)
    ctx.db.flush()
    for position, st in enumerate(st for st in stages if st.id != stage_id):
        st.position = position
    ctx.db.commit()
