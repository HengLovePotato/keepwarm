"""Request dependencies: database session, clock, and the signed-in user's context."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock
from app.config import Settings
from app.domain.timeutil import local_date
from app.errors import Forbidden, Unauthorized
from app.models import AuthSession, User, Workspace
from app.security import hash_token

SESSION_COOKIE = "kw_session"
CSRF_COOKIE = "kw_csrf"
CSRF_HEADER = "x-csrf-token"


def get_db(request: Request) -> Iterator[Session]:
    session: Session = request.app.state.sessionmaker()
    try:
        yield session
    finally:
        session.close()


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


Db = Annotated[Session, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


@dataclass
class Ctx:
    """Everything a service needs to act for the signed-in user."""

    db: Session
    user: User
    workspace: Workspace
    now: datetime

    @property
    def tz(self) -> str:
        return self.workspace.timezone

    @property
    def today(self) -> date:
        return local_date(self.now, self.workspace.timezone)

    @property
    def is_admin(self) -> bool:
        return self.user.role in ("owner", "admin")

    @property
    def is_owner(self) -> bool:
        return self.user.role == "owner"

    def require_admin(self) -> None:
        if not self.is_admin:
            raise Forbidden("Only workspace owners and admins can do that")

    def require_owner(self) -> None:
        if not self.is_owner:
            raise Forbidden("Only the workspace owner can do that")


def current_ctx(request: Request, db: Db, clock: ClockDep, settings: SettingsDep) -> Ctx:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise Unauthorized("Sign in to continue")
    now = clock.now()
    row = db.execute(
        select(AuthSession, User, Workspace)
        .join(User, User.id == AuthSession.user_id)
        .join(Workspace, Workspace.id == User.workspace_id)
        .where(AuthSession.token_hash == hash_token(token))
    ).one_or_none()
    if row is None:
        raise Unauthorized("Your session has ended; sign in again")
    auth_session, user, workspace = row
    if auth_session.expires_at <= now or not user.active:
        raise Unauthorized("Your session has ended; sign in again")
    # Sliding expiry, written at most every five minutes.
    if now - auth_session.last_seen_at > timedelta(minutes=5):
        auth_session.last_seen_at = now
        auth_session.expires_at = now + timedelta(days=settings.session_days)
        db.commit()
    return Ctx(db=db, user=user, workspace=workspace, now=now)


CtxDep = Annotated[Ctx, Depends(current_ctx)]
