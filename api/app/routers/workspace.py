from fastapi import APIRouter

from app import schemas as s
from app.deps import CtxDep, SettingsDep
from app.services import stages, team

router = APIRouter(tags=["workspace"])


@router.get("/workspace", response_model=s.WorkspaceOut)
def get_workspace(ctx: CtxDep) -> s.WorkspaceOut:
    return s.WorkspaceOut.model_validate(ctx.workspace)


@router.patch("/workspace", response_model=s.WorkspaceOut)
def update_workspace(data: s.WorkspaceUpdate, ctx: CtxDep) -> s.WorkspaceOut:
    """Owners and admins: name, time zone, currency and the public web form."""
    team.update_workspace(ctx, data)
    return s.WorkspaceOut.model_validate(ctx.workspace)


@router.get("/users", response_model=list[s.UserOut], tags=["team"])
def list_users(ctx: CtxDep) -> list[s.UserOut]:
    return [s.UserOut.model_validate(u) for u in team.list_users(ctx)]


@router.patch("/users/{user_id}", response_model=s.UserOut, tags=["team"])
def update_user(user_id: int, data: s.UserUpdate, ctx: CtxDep) -> s.UserOut:
    """Anyone can rename themselves or step out of the lead rotation; admins can do that for
    members; only owners change roles."""
    return s.UserOut.model_validate(team.update_user(ctx, user_id, data))


@router.post("/users/{user_id}/deactivate", response_model=s.UserOut, tags=["team"])
def deactivate_user(user_id: int, data: s.DeactivateIn, ctx: CtxDep) -> s.UserOut:
    """Switch a teammate off, signing them out everywhere. Their open deals and tasks must go to
    someone else (``reassign_to``)."""
    return s.UserOut.model_validate(team.deactivate_user(ctx, user_id, data.reassign_to))


@router.post("/users/{user_id}/reactivate", response_model=s.UserOut, tags=["team"])
def reactivate_user(user_id: int, ctx: CtxDep) -> s.UserOut:
    return s.UserOut.model_validate(team.reactivate_user(ctx, user_id))


@router.get("/invites", response_model=list[s.InviteOut], tags=["team"])
def list_invites(ctx: CtxDep) -> list[s.InviteOut]:
    return [s.InviteOut.model_validate(i) for i in team.list_invites(ctx)]


@router.post("/invites", response_model=s.InviteCreated, status_code=201, tags=["team"])
def create_invite(data: s.InviteIn, ctx: CtxDep, settings: SettingsDep) -> s.InviteCreated:
    """Create a join link. The token is returned once and stored only as a hash."""
    return team.create_invite(ctx, settings, data)


@router.delete("/invites/{invite_id}", status_code=204, tags=["team"])
def revoke_invite(invite_id: int, ctx: CtxDep) -> None:
    team.revoke_invite(ctx, invite_id)


@router.get("/stages", response_model=list[s.StageOut], tags=["stages"])
def list_stages(ctx: CtxDep) -> list[s.StageOut]:
    return stages.list_stages(ctx)


@router.post("/stages", response_model=s.StageOut, status_code=201, tags=["stages"])
def create_stage(data: s.StageIn, ctx: CtxDep) -> s.StageOut:
    return s.StageOut.model_validate(stages.create_stage(ctx, data))


@router.patch("/stages/{stage_id}", response_model=s.StageOut, tags=["stages"])
def update_stage(stage_id: int, data: s.StageUpdate, ctx: CtxDep) -> s.StageOut:
    return s.StageOut.model_validate(stages.update_stage(ctx, stage_id, data))


@router.put("/stages/order", response_model=list[s.StageOut], tags=["stages"])
def reorder_stages(data: s.ReorderIn, ctx: CtxDep) -> list[s.StageOut]:
    """Set the pipeline order by listing every stage id once."""
    stages.reorder_stages(ctx, data.ids)
    return stages.list_stages(ctx)


@router.delete("/stages/{stage_id}", status_code=204, tags=["stages"])
def delete_stage(stage_id: int, ctx: CtxDep) -> None:
    """Only stages that no deal (open or closed) has ever been left in can be deleted."""
    stages.delete_stage(ctx, stage_id)
