"""Deal lifecycle and the "needs attention" rules, as pure functions.

State machine::

    open --move--> open (another stage)
    open --win---> won     (needs a value above zero)
    open --lose--> lost    (needs a reason)
    won/lost --reopen--> open (back in the stage it left, with a new next step)
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.domain.rules import RuleError

LOST_REASONS = ("price", "timing", "competitor", "no_decision", "no_fit", "other")


class Flag(StrEnum):
    NO_NEXT_STEP = "no_next_step"
    NEXT_STEP_OVERDUE = "next_step_overdue"
    STALE = "stale"
    CLOSE_DATE_PASSED = "close_date_passed"


# Missing or overdue next steps are the most urgent: nobody is moving the deal.
FLAG_WEIGHT = {
    Flag.NO_NEXT_STEP: 3,
    Flag.NEXT_STEP_OVERDUE: 3,
    Flag.STALE: 2,
    Flag.CLOSE_DATE_PASSED: 1,
}


def check_move(status: str, from_stage_id: int, to_stage_id: int) -> None:
    if status != "open":
        raise RuleError("deal_not_open", "Reopen the deal before moving it", status=409)
    if from_stage_id == to_stage_id:
        raise RuleError("same_stage", "The deal is already in that stage")


def check_win(status: str, value_cents: int) -> None:
    if status != "open":
        raise RuleError("deal_not_open", f"This deal is already {status}", status=409)
    if value_cents <= 0:
        raise RuleError("value_required", "Set the deal value before marking it won")


def check_lose(status: str, reason: str | None) -> None:
    if status != "open":
        raise RuleError("deal_not_open", f"This deal is already {status}", status=409)
    if reason not in LOST_REASONS:
        raise RuleError("reason_required", "Pick why the deal was lost")


def check_reopen(status: str, next_step_due: date, today: date) -> None:
    if status == "open":
        raise RuleError("deal_already_open", "This deal is already open", status=409)
    if next_step_due < today:
        raise RuleError("due_date_in_past", "The next step can't be due in the past")


def check_next_step_due(due: date, today: date) -> None:
    if due < today:
        raise RuleError("due_date_in_past", "The next step can't be due in the past")


@dataclass(frozen=True)
class DealSnapshot:
    status: str
    rot_days: int
    stage_entered_on: date
    last_activity_on: date
    expected_close_date: date | None
    next_step_due: date | None


@dataclass(frozen=True)
class Attention:
    flags: tuple[Flag, ...]
    days_in_stage: int
    days_since_activity: int

    @property
    def score(self) -> int:
        return sum(FLAG_WEIGHT[f] for f in self.flags)


def assess(deal: DealSnapshot, today: date) -> Attention:
    """Work out which warnings an open deal carries today (closed deals carry none)."""
    days_in_stage = max(0, (today - deal.stage_entered_on).days)
    days_idle = max(0, (today - deal.last_activity_on).days)
    flags: list[Flag] = []
    if deal.status == "open":
        if deal.next_step_due is None:
            flags.append(Flag.NO_NEXT_STEP)
        elif deal.next_step_due < today:
            flags.append(Flag.NEXT_STEP_OVERDUE)
        if days_idle > deal.rot_days:
            flags.append(Flag.STALE)
        if deal.expected_close_date is not None and deal.expected_close_date < today:
            flags.append(Flag.CLOSE_DATE_PASSED)
    return Attention(tuple(flags), days_in_stage, days_idle)


def attention_sort_key(attention: Attention, value_cents: int, deal_id: int) -> tuple[int, ...]:
    """Most urgent first, then the biggest deals, then oldest id for a stable order."""
    return (-attention.score, -attention.days_since_activity, -value_cents, deal_id)


def weighted_cents(value_cents: int, probability: int) -> int:
    """Value x probability, rounded half up to whole cents."""
    return (value_cents * probability + 50) // 100
