"""Races that the row locks and constraints must win. Each thread has its own HTTP client and so
its own database session, and a barrier lines the requests up."""

import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from tests.integration.conftest import Api, make_deal


def clone(api: Api, app) -> Api:
    twin = Api(app, fetch_csrf=False)
    for cookie in api.client.cookies.jar:
        twin.client.cookies.jar.set_cookie(cookie)
    return twin


def race(n: int, action) -> list[int]:
    barrier = threading.Barrier(n)

    def run(i: int) -> int:
        barrier.wait()
        return action(i)

    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(run, range(n)))


def test_only_one_of_eight_simultaneous_wins_succeeds(owner, app):
    deal = make_deal(owner, next_step={"title": "Close", "due_date": "2027-01-04"})
    clients = [clone(owner, app) for _ in range(8)]
    statuses = race(8, lambda i: clients[i].post(f"/deals/{deal['id']}/win").status_code)
    assert Counter(statuses) == {200: 1, 409: 7}
    detail = owner.ok(owner.get(f"/deals/{deal['id']}"))
    assert [e["kind"] for e in detail["events"]].count("won") == 1


def test_win_and_lose_at_the_same_time_leaves_one_outcome(owner, app):
    deal = make_deal(owner)
    clients = [clone(owner, app) for _ in range(6)]

    def act(i: int) -> int:
        if i % 2:
            return clients[i].post(f"/deals/{deal['id']}/win").status_code
        return clients[i].post(f"/deals/{deal['id']}/lose", {"reason": "price"}).status_code

    statuses = race(6, act)
    assert statuses.count(200) == 1
    detail = owner.ok(owner.get(f"/deals/{deal['id']}"))
    closing = [e["kind"] for e in detail["events"] if e["kind"] in ("won", "lost")]
    assert closing == [detail["status"]]


def test_only_one_next_step_survives_eight_simultaneous_creates(owner, app):
    deal = make_deal(owner)
    clients = [clone(owner, app) for _ in range(8)]
    statuses = race(
        8,
        lambda i: (
            clients[i]
            .post(
                "/tasks",
                {
                    "title": f"Step {i}",
                    "due_date": "2027-01-04",
                    "deal_id": deal["id"],
                    "is_next_step": True,
                },
            )
            .status_code
        ),
    )
    assert Counter(statuses) == {201: 1, 409: 7}
    open_steps = [
        t
        for t in owner.ok(owner.get("/tasks", params={"deal_id": deal["id"]}))
        if t["is_next_step"]
    ]
    assert len(open_steps) == 1


def test_double_completion_schedules_one_follow_up(owner, app):
    deal = make_deal(owner, next_step={"title": "First", "due_date": "2027-01-04"})
    step = deal["next_step"]["id"]
    clients = [clone(owner, app) for _ in range(4)]
    statuses = race(
        4,
        lambda i: (
            clients[i]
            .post(
                f"/tasks/{step}/complete",
                {"next_step": {"title": f"Follow-up {i}", "due_date": "2027-01-06"}},
            )
            .status_code
        ),
    )
    assert Counter(statuses) == {200: 1, 409: 3}
    tasks = owner.ok(owner.get("/tasks", params={"deal_id": deal["id"], "status": "all"}))
    assert Counter(t["status"] for t in tasks) == {"done": 1, "open": 1}


def test_crossed_merges_do_not_lose_data(owner, app):
    a = owner.ok(owner.post("/contacts", {"first_name": "Ann", "email": "ann@x.example"}), 201)
    b = owner.ok(owner.post("/contacts", {"first_name": "Ann", "phone": "012 111 2222"}), 201)
    make_deal(owner, contact_id=a["id"])
    make_deal(owner, contact_id=b["id"])
    clients = [clone(owner, app) for _ in range(2)]
    pairs = [(a["id"], b["id"]), (b["id"], a["id"])]
    statuses = race(
        2,
        lambda i: (
            clients[i].post(f"/contacts/{pairs[i][0]}/merge", {"other_id": pairs[i][1]}).status_code
        ),
    )
    assert sorted(statuses) == [200, 404]
    contacts = owner.ok(owner.get("/contacts"))["items"]
    assert len(contacts) == 1
    survivor = contacts[0]
    assert survivor["open_deal_count"] == 2
    assert (survivor["email"], survivor["phone"]) == ("ann@x.example", "012 111 2222")


def test_simultaneous_web_leads_are_shared_out_evenly(owner, invite, new_api):
    team = [invite(owner, "member", f"Rep {n}") for n in range(3)]
    owner.ok(owner.patch(f"/users/{owner.user_id}", {"in_lead_rotation": False}))
    anon = [new_api() for _ in range(9)]
    statuses = race(
        9,
        lambda i: (
            anon[i]
            .client.post(
                "/api/v1/public/forms/acme/leads",
                json={"name": f"Lead {i}", "email": f"lead{i}@x.example"},
            )
            .status_code
        ),
    )
    assert statuses == [202] * 9
    deals = owner.ok(owner.get("/deals", params={"limit": 50}))["items"]
    assert Counter(d["owner"]["id"] for d in deals) == {t.user_id: 3 for t in team}


def test_same_new_email_twice_at_once_makes_one_contact(owner, new_api):
    anon = [new_api() for _ in range(4)]
    statuses = race(
        4,
        lambda i: (
            anon[i]
            .client.post(
                "/api/v1/public/forms/acme/leads",
                json={"name": "Twin", "email": "twin@x.example", "company": "Twins Ltd"},
            )
            .status_code
        ),
    )
    assert statuses == [202] * 4
    assert owner.ok(owner.get("/contacts"))["total"] == 1
    assert owner.ok(owner.get("/companies"))["total"] == 1
    assert owner.ok(owner.get("/deals"))["total"] == 1
