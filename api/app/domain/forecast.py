"""Forecast and performance arithmetic, kept free of the database so it can be unit tested.

* Open deals are bucketed by the month of their expected close date. A deal whose close date has
  already passed is *slipped*: it still counts (in the current month if its date is in an earlier
  month), because it is still open. Deals with no close date are reported as *unscheduled*.
* Weighted value = value x the probability of the deal's current stage.
* Won deals are bucketed by the month they were won (in the workspace time zone).
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from app.domain.pipeline import weighted_cents
from app.domain.timeutil import add_months, month_key, month_start


@dataclass(frozen=True)
class OpenDeal:
    value_cents: int
    probability: int
    expected_close_date: date | None
    owner_id: int


@dataclass(frozen=True)
class ClosedDeal:
    status: str  # "won" | "lost"
    value_cents: int
    created_on: date
    closed_on: date
    owner_id: int
    lost_reason: str | None = None


@dataclass
class MonthBucket:
    month: str
    open_count: int = 0
    open_cents: int = 0
    weighted_cents: int = 0
    slipped_count: int = 0
    won_count: int = 0
    won_cents: int = 0


@dataclass
class Forecast:
    months: list[MonthBucket]
    unscheduled_count: int = 0
    unscheduled_cents: int = 0
    unscheduled_weighted_cents: int = 0
    by_owner: dict[int, dict[str, int]] = field(default_factory=dict)


def build_forecast(
    open_deals: list[OpenDeal], won_deals: list[ClosedDeal], today: date, months: int
) -> Forecast:
    if months < 1:
        raise ValueError("months must be at least 1")
    first = month_start(today)
    buckets = [MonthBucket(month_key(add_months(first, i))) for i in range(months)]
    index = {b.month: b for b in buckets}
    result = Forecast(buckets)

    for deal in open_deals:
        weighted = weighted_cents(deal.value_cents, deal.probability)
        owner = result.by_owner.setdefault(
            deal.owner_id, {"open_cents": 0, "weighted_cents": 0, "won_cents": 0}
        )
        owner["open_cents"] += deal.value_cents
        owner["weighted_cents"] += weighted
        if deal.expected_close_date is None:
            result.unscheduled_count += 1
            result.unscheduled_cents += deal.value_cents
            result.unscheduled_weighted_cents += weighted
            continue
        slipped = deal.expected_close_date < today
        key = month_key(max(first, deal.expected_close_date))
        bucket = index.get(key)
        if bucket is None:  # beyond the horizon
            continue
        bucket.open_count += 1
        bucket.open_cents += deal.value_cents
        bucket.weighted_cents += weighted
        if slipped:
            bucket.slipped_count += 1

    for won in won_deals:
        if won.status != "won":
            continue
        bucket = index.get(month_key(won.closed_on))
        if bucket is not None:
            bucket.won_count += 1
            bucket.won_cents += won.value_cents
            owner = result.by_owner.setdefault(
                won.owner_id, {"open_cents": 0, "weighted_cents": 0, "won_cents": 0}
            )
            owner["won_cents"] += won.value_cents
    return result


@dataclass(frozen=True)
class Performance:
    won_count: int
    lost_count: int
    win_rate: float | None
    won_cents: int
    average_won_cents: int | None
    average_cycle_days: float | None
    lost_reasons: dict[str, int]


def performance(closed: list[ClosedDeal]) -> Performance:
    won = [d for d in closed if d.status == "won"]
    lost = [d for d in closed if d.status == "lost"]
    decided = len(won) + len(lost)
    won_cents = sum(d.value_cents for d in won)
    cycles = [(d.closed_on - d.created_on).days for d in won]
    return Performance(
        won_count=len(won),
        lost_count=len(lost),
        win_rate=round(len(won) / decided, 4) if decided else None,
        won_cents=won_cents,
        average_won_cents=round(won_cents / len(won)) if won else None,
        average_cycle_days=round(sum(cycles) / len(cycles), 1) if cycles else None,
        lost_reasons=dict(Counter(d.lost_reason or "other" for d in lost)),
    )


def funnel(furthest_positions: list[int | None], stage_count: int) -> list[int]:
    """How many deals reached each stage position.

    ``furthest_positions`` holds, per deal, the furthest stage position it ever stood in, or
    ``None`` for a deal that was won (a win counts as having passed every stage).
    """
    reached = [0] * stage_count
    for furthest in furthest_positions:
        top = stage_count - 1 if furthest is None else min(furthest, stage_count - 1)
        for position in range(top + 1):
            reached[position] += 1
    return reached


def conversion(reached: list[int]) -> list[float | None]:
    """Share of deals that went from each stage on to the next (``None`` for the last stage)."""
    rates: list[float | None] = []
    for i, count in enumerate(reached):
        if i == len(reached) - 1:
            rates.append(None)
        else:
            rates.append(round(reached[i + 1] / count, 4) if count else None)
    return rates
