from datetime import datetime

from tests.integration.conftest import make_deal, stage_ids


def test_create_deal_with_defaults_and_next_step(owner):
    contact = owner.ok(
        owner.post(
            "/contacts",
            {
                "first_name": "Farid",
                "last_name": "Ismail",
                "company_id": owner.ok(owner.post("/companies", {"name": "Kopi Kita"}), 201)["id"],
            },
        ),
        201,
    )
    deal = make_deal(
        owner,
        contact_id=contact["id"],
        expected_close_date="2027-01-31",
        next_step={"title": "Send quote", "due_date": "2026-12-31"},
    )
    assert deal["stage"]["name"] == "Lead"
    assert deal["owner"]["id"] == owner.user_id
    assert deal["company"]["name"] == "Kopi Kita"  # taken from the contact
    assert deal["weighted_cents"] == 100_00
    assert deal["next_step"]["title"] == "Send quote"
    assert deal["next_step"]["assignee"]["id"] == owner.user_id
    assert deal["attention"] == {"flags": [], "days_in_stage": 0, "days_since_activity": 0}
    assert [e["kind"] for e in deal["events"]] == ["created"]
    log = owner.ok(owner.get("/activities", params={"deal_id": deal["id"]}))
    assert [a["body"] for a in log] == ["Deal created in Lead"]


def test_next_step_cannot_start_in_the_past(owner):
    response = owner.post(
        "/deals", {"title": "x", "next_step": {"title": "late", "due_date": "2026-12-29"}}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "due_date_in_past"
    assert owner.ok(owner.get("/deals"))["total"] == 0


def test_validation_errors_name_the_fields(owner):
    response = owner.post("/deals", {"title": "", "value_cents": -5, "surprise": 1})
    assert response.status_code == 422
    fields = {d["field"] for d in response.json()["error"]["details"]}
    assert fields == {"title", "value_cents", "surprise"}


def test_move_records_history_and_resets_stage_clock(owner, clock):
    ids = stage_ids(owner)
    deal = make_deal(owner)
    clock.advance(days=3)
    moved = owner.ok(owner.post(f"/deals/{deal['id']}/move", {"stage_id": ids[2]}))
    assert moved["stage"]["name"] == "Proposal"
    assert moved["weighted_cents"] == 500_00
    assert moved["attention"]["days_in_stage"] == 0
    assert [(e["kind"], e["from_stage"], e["to_stage"]) for e in moved["events"]] == [
        ("created", None, "Lead"),
        ("moved", "Lead", "Proposal"),
    ]
    same = owner.post(f"/deals/{deal['id']}/move", {"stage_id": ids[2]})
    assert same.status_code == 422


def test_win_needs_value_and_cancels_the_next_step(owner):
    zero = make_deal(owner, value_cents=0)
    assert owner.post(f"/deals/{zero['id']}/win").json()["error"]["code"] == "value_required"
    deal = make_deal(owner, next_step={"title": "Close it", "due_date": "2027-01-02"})
    won = owner.ok(owner.post(f"/deals/{deal['id']}/win"))
    assert won["status"] == "won"
    assert won["closed_at"] is not None
    assert won["next_step"] is None
    assert won["weighted_cents"] == 1000_00
    tasks = owner.ok(owner.get("/tasks", params={"deal_id": deal["id"], "status": "all"}))
    assert [t["status"] for t in tasks] == ["cancelled"]
    again = owner.post(f"/deals/{deal['id']}/win")
    assert again.status_code == 409


def test_lose_needs_a_reason_and_closed_deals_do_not_move(owner):
    ids = stage_ids(owner)
    deal = make_deal(owner)
    assert owner.post(f"/deals/{deal['id']}/lose", {}).status_code == 422
    lost = owner.ok(
        owner.post(f"/deals/{deal['id']}/lose", {"reason": "competitor", "note": "Went cheap"})
    )
    assert (lost["status"], lost["lost_reason"], lost["lost_note"]) == (
        "lost",
        "competitor",
        "Went cheap",
    )
    assert lost["weighted_cents"] == 0
    blocked = owner.post(f"/deals/{deal['id']}/move", {"stage_id": ids[1]})
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "deal_not_open"


def test_reopen_returns_to_the_same_stage_with_a_new_next_step(owner, clock):
    ids = stage_ids(owner)
    deal = make_deal(owner, stage_id=ids[3])
    owner.ok(owner.post(f"/deals/{deal['id']}/lose", {"reason": "timing"}))
    assert owner.post(f"/deals/{deal['id']}/reopen", {}).status_code == 422
    clock.advance(days=20)
    reopened = owner.ok(
        owner.post(
            f"/deals/{deal['id']}/reopen",
            {"next_step": {"title": "Check budget for Q1", "due_date": "2027-01-20"}},
        )
    )
    assert reopened["status"] == "open"
    assert reopened["stage"]["id"] == ids[3]
    assert reopened["lost_reason"] is None
    assert reopened["closed_at"] is None
    assert reopened["next_step"]["title"] == "Check budget for Q1"
    assert reopened["attention"]["days_since_activity"] == 0
    assert [e["kind"] for e in reopened["events"]] == ["created", "lost", "reopened"]
    already = owner.post(
        f"/deals/{deal['id']}/reopen",
        {"next_step": {"title": "x", "due_date": "2027-01-20"}},
    )
    assert already.status_code == 409


def test_changing_owner_moves_their_next_step_too(owner, member):
    deal = make_deal(owner, next_step={"title": "Call", "due_date": "2027-01-04"})
    updated = owner.ok(owner.patch(f"/deals/{deal['id']}", {"owner_id": member.user_id}))
    assert updated["owner"]["id"] == member.user_id
    assert updated["next_step"]["assignee"]["id"] == member.user_id
    # The new owner can now work the deal.
    assert member.patch(f"/deals/{deal['id']}", {"value_cents": 2500_00}).status_code == 200


def test_patch_can_clear_optional_fields(owner):
    company = owner.ok(owner.post("/companies", {"name": "Clearable"}), 201)
    deal = make_deal(owner, company_id=company["id"], expected_close_date="2027-02-01")
    cleared = owner.ok(
        owner.patch(f"/deals/{deal['id']}", {"company_id": None, "expected_close_date": None})
    )
    assert cleared["company"] is None
    assert cleared["expected_close_date"] is None


def test_list_filters_and_search(owner, member):
    ids = stage_ids(owner)
    company = owner.ok(owner.post("/companies", {"name": "Sunway Dental"}), 201)
    a = make_deal(owner, title="Wayfinding", company_id=company["id"])
    b = make_deal(owner, title="Posters", stage_id=ids[1])
    c = make_deal(member, title="Banners")
    owner.ok(owner.post(f"/deals/{b['id']}/win"))
    assert owner.ok(owner.get("/deals", params={"status": "won"}))["total"] == 1
    assert (
        owner.ok(owner.get("/deals", params={"owner_id": member.user_id}))["items"][0]["id"]
        == c["id"]
    )
    found = owner.ok(owner.get("/deals", params={"q": "dental"}))
    assert [d["id"] for d in found["items"]] == [a["id"]]
    page = owner.ok(owner.get("/deals", params={"limit": 2}))
    assert (len(page["items"]), page["total"]) == (2, 3)


def test_board_groups_open_deals_with_totals(owner):
    ids = stage_ids(owner)
    make_deal(owner, value_cents=1000_00, stage_id=ids[2])
    make_deal(owner, value_cents=3000_00, stage_id=ids[2])
    won = make_deal(owner, value_cents=999_00, stage_id=ids[2])
    owner.ok(owner.post(f"/deals/{won['id']}/win"))
    board = owner.ok(owner.get("/pipeline"))
    assert board["currency"] == "MYR"
    proposal = board["columns"][2]
    assert proposal["stage"]["name"] == "Proposal"
    assert len(proposal["deals"]) == 2
    assert proposal["total_cents"] == 4000_00
    assert proposal["weighted_cents"] == 2000_00
    assert [len(c["deals"]) for c in board["columns"]] == [0, 0, 2, 0]


def test_attention_queue_flags_and_orders_deals(owner, clock):
    quiet = make_deal(owner, title="Quiet", next_step={"title": "x", "due_date": "2027-03-01"})
    no_step = make_deal(owner, title="No step", value_cents=50_00)
    overdue = make_deal(
        owner,
        title="Overdue",
        expected_close_date="2027-01-02",
        next_step={"title": "y", "due_date": "2026-12-31"},
    )
    fine = make_deal(owner, title="Fine", next_step={"title": "z", "due_date": "2027-03-01"})
    clock.advance(days=15)  # 2027-01-14: past Lead's 14-day staleness limit
    owner.ok(
        owner.post("/activities", {"kind": "call", "body": "Chatted", "deal_id": fine["id"]}), 201
    )
    queue = owner.ok(owner.get("/deals/attention"))
    flags = {d["title"]: d["attention"]["flags"] for d in queue}
    assert flags == {
        "Overdue": ["next_step_overdue", "stale", "close_date_passed"],
        "No step": ["no_next_step", "stale"],
        "Quiet": ["stale"],
    }
    assert [d["id"] for d in queue] == [overdue["id"], no_step["id"], quiet["id"]]


def test_delete_deal_keeps_contact_timeline(owner):
    contact = owner.ok(owner.post("/contacts", {"first_name": "Keep", "last_name": "Me"}), 201)
    deal = make_deal(owner, contact_id=contact["id"])
    owner.ok(
        owner.post("/activities", {"kind": "call", "body": "Talked", "deal_id": deal["id"]}), 201
    )
    assert owner.delete(f"/deals/{deal['id']}").status_code == 204
    timeline = owner.ok(owner.get("/activities", params={"contact_id": contact["id"]}))
    assert [a["body"] for a in timeline] == [
        f"Deal \u201cSignage refresh\u201d was deleted by {owner.me['user']['name']}",
        "Talked",
    ]
    assert timeline[1]["deal"] is None
    assert owner.get(f"/deals/{deal['id']}").status_code == 404


def test_closed_at_is_the_clock_time(owner, clock):
    clock.set(datetime.fromisoformat("2027-01-05T15:00:00+08:00"))
    deal = make_deal(owner)
    won = owner.ok(owner.post(f"/deals/{deal['id']}/win"))
    assert won["closed_at"].startswith("2027-01-05T07:00:00")
