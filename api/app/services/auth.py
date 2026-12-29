"""Sign-up, sign-in with lock-out, cookie sessions and teammate invites."""

import re
import unicodedata
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import schemas as s
from app.config import Settings
from app.domain.timeutil import is_valid_timezone
from app.errors import Conflict, Invalid, Locked, NotFound, Unauthorized
from app.models import AuthSession, Invite, Stage, User, Workspace
from app.security import hash_password, hash_token, new_token, verify_password

DEFAULT_STAGES = (
    # name, probability %, days without activity before a deal counts as stale
    ("Lead", 10, 14),
    ("Qualified", 25, 10),
    ("Proposal", 50, 7),
    ("Negotiation", 75, 5),
)


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40].strip("-") or "team"


def _unique_slug(db: Session, name: str) -> str:
    base = slugify(name)
    slug, n = base, 1
    while db.scalar(select(func.count()).where(Workspace.slug == slug)):
        n += 1
        slug = f"{base}-{n}"
    return slug


def email_taken(db: Session, email: str) -> bool:
    return bool(db.scalar(select(func.count()).where(func.lower(User.email) == email.lower())))


def register(db: Session, data: s.RegisterIn) -> User:
    if not is_valid_timezone(data.timezone):
        raise Invalid(
            "Unknown time zone",
            details=[{"field": "timezone", "message": "Use an IANA name like Asia/Kuala_Lumpur"}],
        )
    if email_taken(db, data.email):
        raise Conflict("An account with this email already exists", code="email_taken")
    workspace = Workspace(
        name=data.workspace_name,
        slug=_unique_slug(db, data.workspace_name),
        timezone=data.timezone,
        currency=data.currency,
    )
    db.add(workspace)
    db.flush()
    for position, (name, probability, rot_days) in enumerate(DEFAULT_STAGES):
        db.add(
            Stage(
                workspace_id=workspace.id,
                name=name,
                position=position,
                probability=probability,
                rot_days=rot_days,
            )
        )
    user = User(
        workspace_id=workspace.id,
        email=data.email,
        name=data.name,
        password_hash=hash_password(data.password),
        role="owner",
    )
    db.add(user)
    db.flush()
    return user


def authenticate(db: Session, settings: Settings, email: str, password: str, now: datetime) -> User:
    """Check a password. Repeated failures lock the account for a few minutes."""
    user = db.scalars(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    ).one_or_none()
    if user is not None and user.locked_until is not None and user.locked_until > now:
        db.rollback()
        raise Locked("Too many failed attempts. Try again in a few minutes.")
    ok = verify_password(user.password_hash if user else None, password)
    if user is None or not ok or not user.active:
        if user is not None and not ok:
            user.failed_logins += 1
            if user.failed_logins >= settings.login_max_failures:
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                user.failed_logins = 0
            db.commit()
        raise Unauthorized("Email or password is incorrect", code="bad_credentials")
    user.failed_logins = 0
    user.locked_until = None
    return user


def start_session(db: Session, settings: Settings, user: User, now: datetime) -> str:
    token = new_token()
    db.add(
        AuthSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=now + timedelta(days=settings.session_days),
            last_seen_at=now,
        )
    )
    # Housekeeping: drop this user's expired sessions.
    db.execute(
        delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.expires_at <= now)
    )
    return token


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        db.commit()


def end_all_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


def _usable_invite(db: Session, token: str, now: datetime, *, lock: bool = False) -> Invite:
    stmt = select(Invite).where(Invite.token_hash == hash_token(token))
    if lock:
        stmt = stmt.with_for_update()
    invite = db.scalars(stmt).one_or_none()
    if invite is None or invite.accepted_at is not None or invite.expires_at <= now:
        raise NotFound("Invite")
    return invite


def preview_invite(db: Session, token: str, now: datetime) -> s.InvitePreview:
    invite = _usable_invite(db, token, now)
    workspace = db.get_one(Workspace, invite.workspace_id)
    return s.InvitePreview(
        email=invite.email,
        role=invite.role,
        workspace_name=workspace.name,
    )


def accept_invite(db: Session, data: s.JoinIn, now: datetime) -> User:
    invite = _usable_invite(db, data.token, now, lock=True)
    if email_taken(db, invite.email):
        raise Conflict("An account with this email already exists", code="email_taken")
    user = User(
        workspace_id=invite.workspace_id,
        email=invite.email,
        name=data.name,
        password_hash=hash_password(data.password),
        role=invite.role,
    )
    db.add(user)
    invite.accepted_at = now
    db.flush()
    return user
