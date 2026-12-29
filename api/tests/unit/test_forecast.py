from datetime import date

import pytest

from app.domain.forecast import (
    ClosedDeal,
    OpenDeal,
    build_forecast,
    conversion,
    funnel,
    performance,
)

TODAY = date(2026, 12, 30)


def test_open_deals_bucket_by_close_month_and_weight_by_probability():
    result = build_forecast(
        [
            OpenDeal(1000_00, 50, date(2027, 1, 10), 1),
            OpenDeal(2000_00, 25, date(2027, 1, 31), 2),
            OpenDeal(400_00, 75, date(2026, 12, 31), 1),
        ],
        [],
        TODAY,
        3,
    )
    months = {m.month: m for m in result.months}
    assert list(months) == ["2026-12", "2027-01", "2027-02"]
    assert months["2027-01"].open_count == 2
    assert months["2027-01"].open_cents == 3000_00
    assert months["2027-01"].weighted_cents == 1000_00
    assert months["2026-12"].weighted_cents == 300_00
    assert months["2027-02"].open_count == 0


def test_slipped_deals_count_in_the_current_month():
    result = build_forecast(
        [
            OpenDeal(100_00, 10, date(2026, 11, 2), 1),  # last month
            OpenDeal(100_00, 10, date(2026, 12, 29), 1),  # earlier this month
            OpenDeal(100_00, 10, TODAY, 1),  # due today: not slipped yet
        ],
        [],
        TODAY,
        2,
    )
    current = result.months[0]
    assert (current.open_count, current.slipped_count, current.weighted_cents) == (3, 2, 30_00)


def test_unscheduled_and_beyond_horizon():
    result = build_forecast(
        [OpenDeal(500_00, 20, None, 1), OpenDeal(900_00, 50, date(2027, 9, 1), 1)], [], TODAY, 2
    )
    assert (result.unscheduled_count, result.unscheduled_cents) == (1, 500_00)
    assert result.unscheduled_weighted_cents == 100_00
    assert sum(m.open_count for m in result.months) == 0
    # Owners still see their whole pipeline, even beyond the horizon.
    assert result.by_owner[1]["open_cents"] == 1400_00


def test_won_deals_bucket_by_close_month_and_owner():
    won = [
        ClosedDeal("won", 300_00, date(2026, 11, 1), date(2026, 12, 3), 7),
        ClosedDeal("won", 200_00, date(2026, 11, 1), date(2026, 11, 30), 7),  # last month
        ClosedDeal("lost", 999_00, date(2026, 11, 1), date(2026, 12, 4), 7),
    ]
    result = build_forecast([], won, TODAY, 1)
    assert (result.months[0].won_count, result.months[0].won_cents) == (1, 300_00)
    assert result.by_owner[7]["won_cents"] == 300_00


def test_forecast_needs_a_month():
    with pytest.raises(ValueError, match="months"):
        build_forecast([], [], TODAY, 0)


def test_forecast_crosses_the_year():
    result = build_forecast([], [], date(2026, 11, 15), 4)
    assert [m.month for m in result.months] == ["2026-11", "2026-12", "2027-01", "2027-02"]


def test_performance_rates_and_cycle_time():
    closed = [
        ClosedDeal("won", 1000_00, date(2026, 10, 1), date(2026, 10, 31), 1),
        ClosedDeal("won", 500_00, date(2026, 11, 1), date(2026, 11, 11), 1),
        ClosedDeal("lost", 700_00, date(2026, 11, 1), date(2026, 11, 20), 2, "price"),
        ClosedDeal("lost", 100_00, date(2026, 11, 1), date(2026, 11, 20), 2, "price"),
    ]
    p = performance(closed)
    assert (p.won_count, p.lost_count, p.win_rate) == (2, 2, 0.5)
    assert p.won_cents == 1500_00
    assert p.average_won_cents == 750_00
    assert p.average_cycle_days == 20.0
    assert p.lost_reasons == {"price": 2}


def test_performance_with_nothing_closed():
    p = performance([])
    assert p.win_rate is None
    assert p.average_won_cents is None
    assert p.average_cycle_days is None


def test_funnel_counts_furthest_stage_and_wins_reach_everything():
    reached = funnel([0, 0, 1, 2, None], 4)
    assert reached == [5, 3, 2, 1]
    assert conversion(reached) == [0.6, 0.6667, 0.5, None]


def test_conversion_with_empty_stage():
    assert conversion([0, 0]) == [None, None]
