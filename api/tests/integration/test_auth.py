from datetime import timedelta

from tests.integration.conftest import PASSWORD


def test_register_creates_workspace_owner_and_default_pipeline(owner):
    me = owner.ok(owner.get("/auth/me"))
    assert me["user"]["role"] == "owner"
    assert me["workspace"]["slug"] == "acme"
    assert me["workspace"]["timezone"] == "Asia/Kuala_Lumpur"
    assert me["today"] == "2026-12-30"
    stages = owner.ok(owner.get("/stages"))
    assert [(s["name"], s["probability"], s["rot_days"]) for s in stages] == [
        ("Lead", 10, 14),
        ("Qualified", 25, 10),
        ("Proposal", 50, 7),
        ("Negotiation", 75, 5),
    ]


def test_session_cookie_is_http_only(new_api):
    api = new_api()
    response = api.post(
        "/auth/register",
        {
            "workspace_name": "Cookie Co",
            "name": "C",
            "email": "c@cookie.example",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201
    header = response.headers["set-cookie"].lower()
    assert "kw_session=" in header
    assert "httponly" in header
    assert "samesite=lax" in header


def test_second_workspace_with_same_name_gets_a_new_slug(register):
    register("Acme")
    second = register("Acme")
    assert second.me["workspace"]["slug"] == "acme-2"


def test_register_rejects_taken_email_bad_timezone_and_short_password(owner, new_api):
    api = new_api()
    email = owner.me["user"]["email"].upper()
    body = {"workspace_name": "X", "name": "X", "email": email, "password": PASSWORD}
    taken = api.post("/auth/register", body)
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "email_taken"
    bad_tz = api.post("/auth/register", {**body, "email": "new@x.example", "timezone": "Mars/Base"})
    assert bad_tz.status_code == 422
    short = api.post("/auth/register", {**body, "email": "new@x.example", "password": "short"})
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "validation_error"
    assert short.json()["error"]["details"][0]["field"] == "password"


def test_login_logout_and_me(owner, new_api):
    api = new_api()
    assert api.get("/auth/me").status_code == 401
    email = owner.me["user"]["email"]
    api.ok(api.post("/auth/login", {"email": email.upper(), "password": PASSWORD}))
    assert api.get("/auth/me").status_code == 200
    assert api.post("/auth/logout").status_code == 204
    assert api.get("/auth/me").status_code == 401


def test_wrong_password_and_unknown_email_look_the_same(owner, new_api):
    api = new_api()
    wrong = api.post("/auth/login", {"email": owner.me["user"]["email"], "password": "nope"})
    unknown = api.post("/auth/login", {"email": "ghost@x.example", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]


def test_five_failures_lock_the_account_until_it_cools_down(owner, new_api, clock):
    api = new_api()
    email = owner.me["user"]["email"]
    for _ in range(5):
        assert api.post("/auth/login", {"email": email, "password": "bad"}).status_code == 401
    locked = api.post("/auth/login", {"email": email, "password": PASSWORD})
    assert locked.status_code == 423
    clock.advance(minutes=11)
    assert api.post("/auth/login", {"email": email, "password": PASSWORD}).status_code == 200


def test_unsafe_requests_need_the_csrf_header(owner):
    response = owner.client.post("/api/v1/companies", json={"name": "No Token"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    wrong = owner.client.post(
        "/api/v1/companies", json={"name": "Bad Token"}, headers={"X-CSRF-Token": "forged"}
    )
    assert wrong.status_code == 403
    assert owner.post("/companies", {"name": "Good Token"}).status_code == 201


def test_sessions_expire_after_idle_period(owner, clock):
    clock.advance(days=61)  # the test app keeps sessions for 60 idle days
    assert owner.get("/auth/me").status_code == 401


def test_sessions_slide_while_in_use(owner, clock):
    for _ in range(4):
        clock.advance(days=40)
        assert owner.get("/auth/me").status_code == 200


def test_invite_join_flow(owner, new_api):
    created = owner.ok(owner.post("/invites", {"email": "new@acme.example", "role": "admin"}), 201)
    assert created["join_path"] == f"/join/{created['token']}"
    assert [i["email"] for i in owner.ok(owner.get("/invites"))] == ["new@acme.example"]
    preview = new_api().ok(new_api().get(f"/auth/invites/{created['token']}"))
    assert preview == {"email": "new@acme.example", "role": "admin", "workspace_name": "Acme"}
    api = new_api()
    me = api.ok(
        api.post("/auth/join", {"token": created["token"], "name": "Nadia", "password": PASSWORD}),
        201,
    )
    assert me["user"]["role"] == "admin"
    assert me["workspace"]["id"] == owner.me["workspace"]["id"]
    again = new_api().post(
        "/auth/join", {"token": created["token"], "name": "Nadia", "password": PASSWORD}
    )
    assert again.status_code == 404
    assert owner.ok(owner.get("/invites")) == []


def test_expired_and_revoked_invites_do_not_work(owner, new_api, clock):
    first = owner.ok(owner.post("/invites", {"email": "a@acme.example"}), 201)
    second = owner.ok(owner.post("/invites", {"email": "b@acme.example"}), 201)
    assert owner.delete(f"/invites/{second['invite']['id']}").status_code == 204
    clock.advance(days=8)
    for token in (first["token"], second["token"]):
        assert new_api().get(f"/auth/invites/{token}").status_code == 404


def test_only_admins_invite_and_only_owners_invite_admins(owner, member, admin):
    assert member.post("/invites", {"email": "x@acme.example"}).status_code == 403
    assert admin.post("/invites", {"email": "y@acme.example"}).status_code == 201
    assert admin.post("/invites", {"email": "z@acme.example", "role": "admin"}).status_code == 403
    taken = owner.post("/invites", {"email": member.me["user"]["email"]})
    assert taken.status_code == 409


def test_session_last_seen_is_not_written_on_every_request(owner, db, clock):
    from app.models import AuthSession

    owner.get("/auth/me")
    before = db.query(AuthSession).one().last_seen_at
    clock.advance(minutes=2)
    owner.get("/auth/me")
    db.expire_all()
    assert db.query(AuthSession).one().last_seen_at == before
    clock.advance(minutes=4)
    owner.get("/auth/me")
    db.expire_all()
    assert db.query(AuthSession).one().last_seen_at == before + timedelta(minutes=6)
