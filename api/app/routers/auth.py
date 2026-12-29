from datetime import date

from fastapi import APIRouter, Request, Response

from app import schemas as s
from app.config import Settings
from app.deps import SESSION_COOKIE, ClockDep, CtxDep, Db, SettingsDep
from app.domain.timeutil import local_date
from app.models import User, Workspace
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def _me(user: User, workspace: Workspace, today: date) -> s.MeOut:
    return s.MeOut(
        user=s.UserOut.model_validate(user),
        workspace=s.WorkspaceOut.model_validate(workspace),
        today=today,
    )


@router.post("/register", response_model=s.MeOut, status_code=201)
def register(
    data: s.RegisterIn, response: Response, db: Db, clock: ClockDep, settings: SettingsDep
) -> s.MeOut:
    """Create a workspace (with a default four-stage pipeline) and its owner, and sign in."""
    user = auth.register(db, data)
    token = auth.start_session(db, settings, user, clock.now())
    db.commit()
    _set_session(response, settings, token)
    workspace = db.get_one(Workspace, user.workspace_id)
    return _me(user, workspace, local_date(clock.now(), workspace.timezone))


@router.post("/login", response_model=s.MeOut)
def login(
    data: s.LoginIn, response: Response, db: Db, clock: ClockDep, settings: SettingsDep
) -> s.MeOut:
    """Sign in. Five wrong passwords in a row lock the account for ten minutes."""
    now = clock.now()
    user = auth.authenticate(db, settings, data.email, data.password, now)
    token = auth.start_session(db, settings, user, now)
    db.commit()
    _set_session(response, settings, token)
    workspace = db.get_one(Workspace, user.workspace_id)
    return _me(user, workspace, local_date(now, workspace.timezone))


@router.post("/logout", status_code=204, summary="Sign out")
def logout(request: Request, response: Response, db: Db) -> None:
    auth.end_session(db, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=s.MeOut, summary="Current user")
def me(ctx: CtxDep) -> s.MeOut:
    return _me(ctx.user, ctx.workspace, ctx.today)


@router.get("/invites/{token}", response_model=s.InvitePreview)
def invite_preview(token: str, db: Db, clock: ClockDep) -> s.InvitePreview:
    """What a join link is for, so the join page can greet the teammate."""
    return auth.preview_invite(db, token, clock.now())


@router.post("/join", response_model=s.MeOut, status_code=201)
def join(
    data: s.JoinIn, response: Response, db: Db, clock: ClockDep, settings: SettingsDep
) -> s.MeOut:
    """Accept an invite: create the teammate's account and sign them in."""
    now = clock.now()
    user = auth.accept_invite(db, data, now)
    token = auth.start_session(db, settings, user, now)
    db.commit()
    _set_session(response, settings, token)
    workspace = db.get_one(Workspace, user.workspace_id)
    return _me(user, workspace, local_date(now, workspace.timezone))
