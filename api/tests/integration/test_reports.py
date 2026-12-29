from tests.integration.conftest import make_deal, stage_ids


def test_forecast_weights_by_stage_and_month(owner, member):
    ids = stage_ids(owner)
    make_deal(owner, value_cents=1000_00, stage_id=ids[2], expected_close_date="2027-01-15")
    make_deal(member, value_cents=2000_00, stage_id=ids[0], expected_close_date="2027-01-20")
    make_deal(owner, value_cents=400_00, stage_id=ids[3], expected_close_date="2026-12-01")
    make_deal(owner, value_cents=300_00, stage_id=ids[1])
    won = make_deal(owner, value_cents=800_00)
    owner.ok(owner.post(f"/deals/{won['id']}/win"))
    result = owner.ok(owner.get("/reports/forecast", params={"months": 3}))
    months = {m["month"]: m for m in result["months"]}
    assert list(months) == ["2026-12", "2027-01", "2027-02"]
    assert months["2026-12"] == {
        "month": "2026-12",
        "open_count": 1,
        "open_cents": 400_00,
        "weighted_cents": 300_00,
        "slipped_count": 1,
        "won_count": 1,
        "won_cents": 800_00,
    }
    assert months["2027-01"]["weighted_cents"] == 500_00 + 200_00
    assert (result["unscheduled_count"], result["unscheduled_weighted_cents"]) == (1, 75_00)
    by_owner = {o["owner"]["id"]: o for o in result["by_owner"]}
    assert by_owner[owner.user_id]["won_cents"] == 800_00
    assert by_owner[member.user_id]["weighted_cents"] == 200_00
    assert owner.get("/reports/forecast", params={"months": 13}).status_code == 422


def test_performance_win_rate_cycle_and_funnel(owner, clock):
    ids = stage_ids(owner)
    a = make_deal(owner, value_cents=1000_00)
    b = make_deal(owner, value_cents=3000_00)
    c = make_deal(owner, value_cents=500_00)
    make_deal(owner, value_cents=100_00)  # still open in Lead
    clock.advance(days=10)
    owner.ok(owner.post(f"/deals/{a['id']}/move", {"stage_id": ids[2]}))
    owner.ok(owner.post(f"/deals/{a['id']}/win"))
    owner.ok(owner.post(f"/deals/{b['id']}/move", {"stage_id": ids[1]}))
    clock.advance(days=10)
    owner.ok(owner.post(f"/deals/{b['id']}/win"))
    owner.ok(owner.post(f"/deals/{c['id']}/lose", {"reason": "price"}))
    report = owner.ok(owner.get("/reports/performance", params={"days": 30}))
    assert (report["won_count"], report["lost_count"], report["win_rate"]) == (2, 1, 0.6667)
    assert report["won_cents"] == 4000_00
    assert report["average_won_cents"] == 2000_00
    assert report["average_cycle_days"] == 15.0
    assert report["lost_reasons"] == {"price": 1}
    funnel = [(f["stage"]["name"], f["reached"]) for f in report["funnel"]]
    assert funnel == [("Lead", 4), ("Qualified", 2), ("Proposal", 2), ("Negotiation", 2)]
    assert report["funnel"][0]["conversion_to_next"] == 0.5
    assert report["by_owner"][0]["won_count"] == 2
    assert report["since"] == "2026-12-20"


def test_dashboard_shows_my_tasks_and_deals_needing_attention(owner, member, clock):
    mine = make_deal(member, title="Mine", next_step={"title": "Call", "due_date": "2026-12-31"})
    make_deal(owner, title="Owner's, no step")
    member.ok(member.post("/tasks", {"title": "Today thing", "due_date": "2027-01-01"}), 201)
    member.ok(member.post("/tasks", {"title": "Later", "due_date": "2027-02-01"}), 201)
    clock.advance(days=2)  # 2027-01-01
    board = member.ok(member.get("/dashboard"))
    assert board["today"] == "2027-01-01"
    assert [t["title"] for t in board["my_overdue"]] == ["Call"]
    assert [t["title"] for t in board["my_today"]] == ["Today thing"]
    # Members see their own deals in the attention list; admins see everyone's.
    assert [d["id"] for d in board["needs_attention"]] == [mine["id"]]
    owner_view = owner.ok(owner.get("/dashboard"))
    assert len(owner_view["needs_attention"]) == 2
    assert owner_view["open_count"] == 2
    assert owner_view["open_cents"] == 2000_00
