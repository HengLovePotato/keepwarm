from datetime import date
from typing import Any

import pytest

from app.domain.pipeline import (
    DealSnapshot,
    Flag,
    assess,
    attention_sort_key,
    check_lose,
    check_move,
    check_next_step_due,
    check_reopen,
    check_win,
    weighted_cents,
)
from app.domain.rules import RuleError

TODAY = date(2026, 12, 30)


def snap(**overrides: object) -> DealSnapshot:
    base: dict[str, Any] = {
        "status": "open",
        "rot_days": 7,
        "stage_entered_on": date(2026, 12, 28),
        "last_activity_on": date(2026, 12, 29),
        "expected_close_date": date(2027, 1, 15),
        "next_step_due": date(2026, 12, 31),
    }
    base.update(overrides)
    return DealSnapshot(**base)


def test_healthy_deal_has_no_flags():
    result = assess(snap(), TODAY)
    assert result.flags == ()
    assert result.days_in_stage == 2
    assert result.days_since_activity == 1
    assert result.score == 0


def test_missing_next_step_is_flagged():
    assert assess(snap(next_step_due=None), TODAY).flags == (Flag.NO_NEXT_STEP,)


def test_next_step_due_today_is_not_overdue():
    assert assess(snap(next_step_due=TODAY), TODAY).flags == ()


def test_next_step_due_yesterday_is_overdue():
    flags = assess(snap(next_step_due=date(2026, 12, 29)), TODAY).flags
    assert flags == (Flag.NEXT_STEP_OVERDUE,)


def test_stale_only_after_more_than_rot_days():
    on_the_edge = snap(last_activity_on=date(2026, 12, 23))  # exactly 7 days
    assert Flag.STALE not in assess(on_the_edge, TODAY).flags
    over = snap(last_activity_on=date(2026, 12, 22))  # 8 days
    assert Flag.STALE in assess(over, TODAY).flags


def test_close_date_in_the_past_is_flagged():
    flags = assess(snap(expected_close_date=date(2026, 12, 29)), TODAY).flags
    assert flags == (Flag.CLOSE_DATE_PASSED,)


def test_unscheduled_close_date_is_fine():
    assert assess(snap(expected_close_date=None), TODAY).flags == ()


def test_closed_deals_carry_no_flags():
    result = assess(snap(status="won", next_step_due=None, rot_days=1), TODAY)
    assert result.flags == ()


def test_all_flags_and_score():
    result = assess(
        snap(
            next_step_due=date(2026, 12, 1),
            last_activity_on=date(2026, 12, 1),
            expected_close_date=date(2026, 12, 15),
        ),
        TODAY,
    )
    assert set(result.flags) == {Flag.NEXT_STEP_OVERDUE, Flag.STALE, Flag.CLOSE_DATE_PASSED}
    assert result.score == 6


def test_future_dates_never_give_negative_days():
    result = assess(
        snap(stage_entered_on=date(2027, 1, 1), last_activity_on=date(2027, 1, 1)), TODAY
    )
    assert result.days_in_stage == 0
    assert result.days_since_activity == 0


def test_attention_order_prefers_urgency_then_idle_then_value():
    urgent = assess(snap(next_step_due=None), TODAY)
    mild = assess(snap(expected_close_date=date(2026, 1, 1)), TODAY)
    keys = sorted(
        [
            (attention_sort_key(mild, 900_00, 1), "mild"),
            (attention_sort_key(urgent, 100_00, 2), "urgent-small"),
            (attention_sort_key(urgent, 500_00, 3), "urgent-big"),
        ]
    )
    assert [k[1] for k in keys] == ["urgent-big", "urgent-small", "mild"]


@pytest.mark.parametrize(
    ("value", "probability", "expected"),
    [
        (1000_00, 25, 250_00),
        (999, 50, 500),
        (1, 50, 1),
        (1, 49, 0),
        (0, 100, 0),
        (12345, 100, 12345),
    ],
)
def test_weighted_cents_rounds_half_up(value, probability, expected):
    assert weighted_cents(value, probability) == expected


def test_move_rules():
    check_move("open", 1, 2)
    with pytest.raises(RuleError) as same:
        check_move("open", 1, 1)
    assert same.value.code == "same_stage"
    with pytest.raises(RuleError) as closed:
        check_move("won", 1, 2)
    assert (closed.value.code, closed.value.status) == ("deal_not_open", 409)


def test_win_needs_open_deal_with_value():
    check_win("open", 1)
    with pytest.raises(RuleError) as no_value:
        check_win("open", 0)
    assert no_value.value.code == "value_required"
    with pytest.raises(RuleError) as lost:
        check_win("lost", 100)
    assert lost.value.status == 409


def test_lose_needs_known_reason():
    check_lose("open", "price")
    with pytest.raises(RuleError) as no_reason:
        check_lose("open", None)
    assert no_reason.value.code == "reason_required"
    with pytest.raises(RuleError):
        check_lose("open", "because")
    with pytest.raises(RuleError):
        check_lose("won", "price")


def test_reopen_rules():
    check_reopen("won", TODAY, TODAY)
    check_reopen("lost", date(2027, 1, 2), TODAY)
    with pytest.raises(RuleError) as already:
        check_reopen("open", TODAY, TODAY)
    assert already.value.code == "deal_already_open"
    with pytest.raises(RuleError) as past:
        check_reopen("lost", date(2026, 12, 29), TODAY)
    assert past.value.code == "due_date_in_past"


def test_next_step_cannot_be_due_in_the_past():
    check_next_step_due(TODAY, TODAY)
    with pytest.raises(RuleError):
        check_next_step_due(date(2026, 12, 29), TODAY)
