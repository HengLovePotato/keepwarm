"""Request and response models. Money is always integer cents in the workspace currency; dates
without a time (due dates, close dates) are calendar days in the workspace time zone."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Role = Literal["owner", "admin", "member"]
InviteRole = Literal["admin", "member"]
DealStatus = Literal["open", "won", "lost"]
LostReason = Literal["price", "timing", "competitor", "no_decision", "no_fit", "other"]
Source = Literal["manual", "web_form", "referral", "outbound", "event", "other"]
ActivityKind = Literal["call", "email", "meeting", "note"]
TaskStatus = Literal["open", "done", "cancelled"]
FlagName = Literal["no_next_step", "next_step_overdue", "stale", "close_date_passed"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Cents = Annotated[int, Field(ge=0, le=10_000_000_000_00)]


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


# ---------------------------------------------------------------- shared


class Ref(Model):
    id: int
    name: str


class Page[T](BaseModel):
    items: list[T]
    total: int


# ---------------------------------------------------------------- auth, workspace, team


class WorkspaceOut(Model):
    id: int
    name: str
    slug: str
    timezone: str
    currency: str
    form_enabled: bool
    form_intro: str | None


class UserOut(Model):
    id: int
    name: str
    email: str
    role: Role
    active: bool
    in_lead_rotation: bool


class MeOut(BaseModel):
    user: UserOut
    workspace: WorkspaceOut
    today: date


class RegisterIn(Input):
    workspace_name: Name
    name: Name
    email: EmailStr
    password: Password
    timezone: str = "UTC"
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] = "USD"


class LoginIn(Input):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class JoinIn(Input):
    token: Annotated[str, StringConstraints(min_length=10, max_length=100)]
    name: Name
    password: Password


class InvitePreview(BaseModel):
    email: str
    role: InviteRole
    workspace_name: str


class WorkspaceUpdate(Input):
    name: Name | None = None
    timezone: str | None = None
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] | None = None
    form_enabled: bool | None = None
    form_intro: Notes | None = None


class UserUpdate(Input):
    name: Name | None = None
    role: Role | None = None
    in_lead_rotation: bool | None = None


class DeactivateIn(Input):
    reassign_to: int | None = Field(
        default=None, description="Teammate who takes over the user's open deals and tasks"
    )


class InviteIn(Input):
    email: EmailStr
    role: InviteRole = "member"


class InviteOut(Model):
    id: int
    email: str
    role: InviteRole
    created_at: datetime
    expires_at: datetime
    accepted_at: datetime | None


class InviteCreated(BaseModel):
    invite: InviteOut
    token: str = Field(description="Shown once: send the join link to the teammate")
    join_path: str


# ---------------------------------------------------------------- stages


class StageIn(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    probability: int = Field(ge=0, le=100)
    rot_days: int = Field(ge=1, le=365, description="Days without activity before a deal is stale")


class StageUpdate(Input):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None
    ) = None
    probability: int | None = Field(default=None, ge=0, le=100)
    rot_days: int | None = Field(default=None, ge=1, le=365)


class StageOut(Model):
    id: int
    name: str
    position: int
    probability: int
    rot_days: int
    open_count: int = 0
    deal_count: int = 0


class ReorderIn(Input):
    ids: list[int] = Field(min_length=1)


# ---------------------------------------------------------------- companies and contacts


class CompanyIn(Input):
    name: Title
    domain: Annotated[str, StringConstraints(strip_whitespace=True, max_length=253)] | None = None
    phone: Phone | None = None
    notes: Notes | None = None
    owner_id: int | None = None

    _blank = field_validator("domain", "phone", "notes", mode="before")(_blank_to_none)

    @field_validator("domain")
    @classmethod
    def _domain(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.lower().removeprefix("https://").removeprefix("http://")
        value = value.removeprefix("www.").split("/")[0]
        if "." not in value or " " in value:
            raise ValueError("Enter a domain like example.com")
        return value


class CompanyUpdate(CompanyIn):
    name: Title | None = None  # type: ignore[assignment]


class CompanyOut(Model):
    id: int
    name: str
    domain: str | None
    phone: str | None
    notes: str | None
    owner: Ref | None
    contact_count: int
    open_deal_count: int
    open_cents: int
    created_at: datetime


class ContactIn(Input):
    first_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]
    last_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    email: EmailStr | None = None
    phone: Phone | None = None
    title: ShortText | None = None
    company_id: int | None = None
    notes: Notes | None = None
    owner_id: int | None = None

    _blank = field_validator("email", "phone", "title", "notes", mode="before")(_blank_to_none)


class ContactUpdate(Input):
    first_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    last_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    email: EmailStr | None = None
    phone: Phone | None = None
    title: ShortText | None = None
    company_id: int | None = None
    notes: Notes | None = None
    owner_id: int | None = None

    _blank = field_validator("email", "phone", "title", "notes", mode="before")(_blank_to_none)


class ContactOut(Model):
    id: int
    first_name: str
    last_name: str
    full_name: str
    email: str | None
    phone: str | None
    title: str | None
    notes: str | None
    company: Ref | None
    owner: Ref | None
    open_deal_count: int
    created_at: datetime


class DuplicateOut(BaseModel):
    first: ContactOut
    second: ContactOut
    reasons: list[Literal["same_phone", "same_email", "same_name"]]


class MergeIn(Input):
    other_id: int = Field(description="Contact folded into this one and then deleted")


# ---------------------------------------------------------------- deals


class NextStepIn(Input):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    due_date: date
    assignee_id: int | None = Field(default=None, description="Defaults to the deal owner")


class DealIn(Input):
    title: Title
    value_cents: Cents = 0
    stage_id: int | None = Field(default=None, description="Defaults to the first stage")
    company_id: int | None = None
    contact_id: int | None = None
    owner_id: int | None = Field(default=None, description="Defaults to you")
    expected_close_date: date | None = None
    source: Source = "manual"
    next_step: NextStepIn | None = None


class DealUpdate(Input):
    title: Title | None = None
    value_cents: Cents | None = None
    company_id: int | None = None
    contact_id: int | None = None
    owner_id: int | None = None
    expected_close_date: date | None = None
    source: Source | None = None


class StageRef(Model):
    id: int
    name: str
    probability: int
    position: int


class NextStepOut(Model):
    id: int
    title: str
    due_date: date
    assignee: Ref


class AttentionOut(BaseModel):
    flags: list[FlagName]
    days_in_stage: int
    days_since_activity: int


class DealOut(Model):
    id: int
    title: str
    value_cents: int
    weighted_cents: int
    status: DealStatus
    stage: StageRef
    company: Ref | None
    contact: Ref | None
    owner: Ref
    expected_close_date: date | None
    source: Source
    lost_reason: LostReason | None
    lost_note: str | None
    closed_at: datetime | None
    stage_entered_at: datetime
    last_activity_at: datetime
    created_at: datetime
    next_step: NextStepOut | None
    attention: AttentionOut


class DealEventOut(BaseModel):
    id: int
    kind: Literal["created", "moved", "won", "lost", "reopened"]
    from_stage: str | None
    to_stage: str | None
    user: str | None
    at: datetime


class DealDetail(DealOut):
    events: list[DealEventOut]


class MoveIn(Input):
    stage_id: int


class LoseIn(Input):
    reason: LostReason
    note: Notes | None = None


class ReopenIn(Input):
    next_step: NextStepIn


class BoardColumn(BaseModel):
    stage: StageOut
    deals: list[DealOut]
    total_cents: int
    weighted_cents: int


class BoardOut(BaseModel):
    columns: list[BoardColumn]
    currency: str


# ---------------------------------------------------------------- activities and tasks


class ActivityIn(Input):
    kind: ActivityKind
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
    occurred_at: datetime | None = Field(default=None, description="Defaults to now")
    deal_id: int | None = None
    contact_id: int | None = None
    company_id: int | None = None


class DealRef(Model):
    id: int
    title: str


class ActivityOut(BaseModel):
    id: int
    kind: Literal["call", "email", "meeting", "note", "system"]
    body: str
    occurred_at: datetime
    deal: DealRef | None
    contact: Ref | None
    company: Ref | None
    user: Ref | None


class TaskIn(Input):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    due_date: date
    assignee_id: int | None = Field(default=None, description="Defaults to you")
    deal_id: int | None = None
    contact_id: int | None = None
    is_next_step: bool = False


class TaskUpdate(Input):
    title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    due_date: date | None = None
    assignee_id: int | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    due_date: date
    status: TaskStatus
    is_next_step: bool
    deal: DealRef | None
    contact: Ref | None
    assignee: Ref
    completed_at: datetime | None
    overdue: bool
    due_today: bool


class CompleteIn(Input):
    next_step: NextStepIn | None = Field(
        default=None, description="For a deal's next step: schedule the one after it"
    )


class CompleteOut(BaseModel):
    task: TaskOut
    next_step: TaskOut | None


# ---------------------------------------------------------------- reports and dashboard


class MonthOut(BaseModel):
    month: str
    open_count: int
    open_cents: int
    weighted_cents: int
    slipped_count: int
    won_count: int
    won_cents: int


class OwnerForecast(BaseModel):
    owner: Ref
    open_cents: int
    weighted_cents: int
    won_cents: int


class ForecastOut(BaseModel):
    currency: str
    months: list[MonthOut]
    unscheduled_count: int
    unscheduled_cents: int
    unscheduled_weighted_cents: int
    by_owner: list[OwnerForecast]


class FunnelStep(BaseModel):
    stage: Ref
    reached: int
    conversion_to_next: float | None


class OwnerPerformance(BaseModel):
    owner: Ref
    won_count: int
    lost_count: int
    win_rate: float | None
    won_cents: int


class PerformanceOut(BaseModel):
    currency: str
    days: int
    since: date
    won_count: int
    lost_count: int
    win_rate: float | None
    won_cents: int
    average_won_cents: int | None
    average_cycle_days: float | None
    lost_reasons: dict[str, int]
    funnel: list[FunnelStep]
    by_owner: list[OwnerPerformance]


class DashboardOut(BaseModel):
    today: date
    currency: str
    my_overdue: list[TaskOut]
    my_today: list[TaskOut]
    needs_attention: list[DealOut]
    open_count: int
    open_cents: int
    weighted_this_month_cents: int
    won_this_month_cents: int


# ---------------------------------------------------------------- public web form


class PublicFormOut(BaseModel):
    workspace_name: str
    intro: str | None


class LeadIn(Input):
    name: Name
    email: EmailStr
    company: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    phone: Phone | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)] | None = None
    # Honeypot: real people never see or fill this field.
    website: str | None = Field(default=None, max_length=200)

    _blank = field_validator("company", "phone", "message", mode="before")(_blank_to_none)


class LeadAccepted(BaseModel):
    received: bool = True
