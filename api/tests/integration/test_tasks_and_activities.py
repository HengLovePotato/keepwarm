from datetime import datetime, timedelta

from tests.integration.conftest import make_deal


def test_plain_task_lifecycle(owner):
    task = owner.ok(
        owner.post("/tasks", {"title": "Update price list", "due_date": "2026-12-30"}), 201
    )
    assert (task["due_today"], task["overdue"], task["is_next_step"]) == (True, False, False)
    edited = owner.ok(owner.patch(f"/tasks/{task['id']}", {"title": "Update 2027 prices"}))
    assert edited["title"] == "Update 2027 prices"
    done = owner.ok(owner.post(f"/tasks/{task['id']}/complete", {}))
    assert done["task"]["status"] == "done"
    assert done["next_step"] is None
    assert owner.ok(owner.get("/tasks")) == []
    assert len(owner.ok(owner.get("/tasks", params={"status": "done"}))) == 1
    assert owner.patch(f"/tasks/{task['id']}", {"title": "x"}).status_code == 409
    assert owner.ok(owner.post(f"/tasks/{task['id']}/reopen"))["status"] == "open"
    assert owner.delete(f"/tasks/{task['id']}").status_code == 204


def test_tasks_cannot_be_due_in_the_past(owner):
    assert owner.post("/tasks", {"title": "x", "due_date": "2026-12-29"}).status_code == 422


def test_overdue_follows_the_clock(owner, clock):
    task = owner.ok(owner.post("/tasks", {"title": "Ring", "due_date": "2026-12-31"}), 201)
    clock.advance(days=2)
    listed = owner.ok(owner.get("/tasks"))
    assert listed[0]["id"] == task["id"]
    assert listed[0]["overdue"] is True


def test_one_open_next_step_per_deal(owner):
    deal = make_deal(owner, next_step={"title": "First", "due_date": "2027-01-04"})
    second = owner.post(
        "/tasks",
        {"title": "Second", "due_date": "2027-01-05", "deal_id": deal["id"], "is_next_step": True},
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "next_step_exists"
    # Ordinary tasks on the deal are fine.
    owner.ok(
        owner.post(
            "/tasks", {"title": "Side job", "due_date": "2027-01-05", "deal_id": deal["id"]}
        ),
        201,
    )
    assert (
        owner.post(
            "/tasks", {"title": "x", "due_date": "2027-01-05", "is_next_step": True}
        ).status_code
        == 422
    )


def test_completing_a_next_step_schedules_the_next_and_warms_the_deal(owner, clock):
    deal = make_deal(owner, next_step={"title": "Send quote", "due_date": "2027-01-04"})
    clock.advance(days=5)
    step_id = deal["next_step"]["id"]
    result = owner.ok(
        owner.post(
            f"/tasks/{step_id}/complete",
            {"next_step": {"title": "Follow up on quote", "due_date": "2027-01-08"}},
        )
    )
    assert result["task"]["status"] == "done"
    assert result["next_step"]["title"] == "Follow up on quote"
    assert result["next_step"]["is_next_step"] is True
    refreshed = owner.ok(owner.get(f"/deals/{deal['id']}"))
    assert refreshed["next_step"]["id"] == result["next_step"]["id"]
    assert refreshed["attention"]["days_since_activity"] == 0
    log = owner.ok(owner.get("/activities", params={"deal_id": deal["id"]}))
    assert log[0]["body"] == "Done: Send quote"


def test_completing_with_a_bad_next_step_changes_nothing(owner):
    deal = make_deal(owner, next_step={"title": "Send quote", "due_date": "2027-01-04"})
    step_id = deal["next_step"]["id"]
    bad = owner.post(
        f"/tasks/{step_id}/complete", {"next_step": {"title": "Late", "due_date": "2026-12-01"}}
    )
    assert bad.status_code == 422
    still = owner.ok(owner.get(f"/deals/{deal['id']}"))
    assert still["next_step"]["id"] == step_id


def test_reopening_a_next_step_when_another_exists_conflicts(owner):
    deal = make_deal(owner, next_step={"title": "A", "due_date": "2027-01-04"})
    first = deal["next_step"]["id"]
    owner.ok(
        owner.post(
            f"/tasks/{first}/complete", {"next_step": {"title": "B", "due_date": "2027-01-05"}}
        )
    )
    assert owner.post(f"/tasks/{first}/reopen").status_code == 409


def test_only_people_involved_can_touch_a_task(owner, member, admin):
    task = owner.ok(owner.post("/tasks", {"title": "Owner's", "due_date": "2027-01-04"}), 201)
    assert member.post(f"/tasks/{task['id']}/complete", {}).status_code == 403
    assert admin.post(f"/tasks/{task['id']}/complete", {}).status_code == 200
    assigned = owner.ok(
        owner.post(
            "/tasks",
            {"title": "For Mia", "due_date": "2027-01-04", "assignee_id": member.user_id},
        ),
        201,
    )
    assert member.post(f"/tasks/{assigned['id']}/complete", {}).status_code == 200
    mine = member.ok(member.get("/tasks", params={"status": "done"}))
    assert [t["title"] for t in mine] == ["For Mia"]
    everyone = member.ok(member.get("/tasks", params={"scope": "all", "status": "done"}))
    assert len(everyone) == 2


def test_logging_on_a_deal_files_it_under_contact_and_company(owner, clock):
    company = owner.ok(owner.post("/companies", {"name": "Atlas"}), 201)
    contact = owner.ok(
        owner.post("/contacts", {"first_name": "Gopal", "company_id": company["id"]}), 201
    )
    deal = make_deal(owner, contact_id=contact["id"])
    clock.advance(days=4)
    entry = owner.ok(
        owner.post("/activities", {"kind": "meeting", "body": "Site visit", "deal_id": deal["id"]}),
        201,
    )
    assert entry["contact"]["name"] == "Gopal"
    assert entry["company"]["name"] == "Atlas"
    assert entry["user"]["id"] == owner.user_id
    for key, value in (("contact_id", contact["id"]), ("company_id", company["id"])):
        bodies = [a["body"] for a in owner.ok(owner.get("/activities", params={key: value}))]
        assert "Site visit" in bodies
    assert owner.ok(owner.get(f"/deals/{deal['id']}"))["attention"]["days_since_activity"] == 0


def test_backdated_activity_does_not_cool_a_deal(owner, clock):
    deal = make_deal(owner)
    clock.advance(days=3)
    owner.ok(
        owner.post("/activities", {"kind": "note", "body": "Today", "deal_id": deal["id"]}), 201
    )
    earlier = (clock.now() - timedelta(days=2)).isoformat()
    owner.ok(
        owner.post(
            "/activities",
            {"kind": "call", "body": "Earlier", "deal_id": deal["id"], "occurred_at": earlier},
        ),
        201,
    )
    assert owner.ok(owner.get(f"/deals/{deal['id']}"))["attention"]["days_since_activity"] == 0


def test_activity_rules(owner, member):
    deal = make_deal(owner)
    assert owner.post("/activities", {"kind": "note", "body": "Orphan"}).status_code == 422
    future = (datetime.fromisoformat("2026-12-31T12:00:00+08:00")).isoformat()
    ahead = owner.post(
        "/activities",
        {"kind": "call", "body": "Later", "deal_id": deal["id"], "occurred_at": future},
    )
    assert ahead.status_code == 422
    assert ahead.json()["error"]["code"] == "activity_in_future"
    assert (
        owner.post(
            "/activities", {"kind": "system", "body": "x", "deal_id": deal["id"]}
        ).status_code
        == 422
    )
    mine = member.ok(
        member.post("/activities", {"kind": "note", "body": "Mia's", "deal_id": deal["id"]}), 201
    )
    theirs = owner.ok(
        owner.post("/activities", {"kind": "note", "body": "Own", "deal_id": deal["id"]}), 201
    )
    assert member.delete(f"/activities/{theirs['id']}").status_code == 403
    assert member.delete(f"/activities/{mine['id']}").status_code == 204
    system = owner.ok(owner.get("/activities", params={"deal_id": deal["id"]}))[-1]
    assert system["kind"] == "system"
    assert owner.delete(f"/activities/{system['id']}").status_code == 403
