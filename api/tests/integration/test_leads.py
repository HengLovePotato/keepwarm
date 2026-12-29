from tests.integration.conftest import make_deal

LEAD = {
    "name": "Lisa Simpson",
    "email": "lisa@springfield.example",
    "company": "Springfield Elementary",
    "phone": "+60 12-000 1111",
    "message": "We need 30 banners for sports day.",
}


def public_post(api, slug, body):
    # No session and no CSRF header: the form is public.
    return api.client.post(f"/api/v1/public/forms/{slug}/leads", json=body)


def test_public_form_details(owner, new_api):
    owner.ok(owner.patch("/workspace", {"form_intro": "Tell us about your job"}))
    anon = new_api()
    assert anon.ok(anon.get("/public/forms/acme")) == {
        "workspace_name": "Acme",
        "intro": "Tell us about your job",
    }
    assert anon.get("/public/forms/nope").status_code == 404


def test_lead_creates_contact_company_deal_and_reply_step(owner, new_api):
    anon = new_api()
    assert public_post(anon, "acme", LEAD).status_code == 202
    deals = owner.ok(owner.get("/deals"))["items"]
    assert len(deals) == 1
    deal = deals[0]
    assert deal["title"] == "Springfield Elementary: web enquiry"
    assert deal["source"] == "web_form"
    assert deal["stage"]["name"] == "Lead"
    assert deal["contact"]["name"] == "Lisa Simpson"
    assert deal["company"]["name"] == "Springfield Elementary"
    assert deal["next_step"]["title"] == "Reply to Lisa's web enquiry"
    assert deal["next_step"]["due_date"] == "2026-12-30"
    log = [a["body"] for a in owner.ok(owner.get("/activities", params={"deal_id": deal["id"]}))]
    assert any("We need 30 banners" in body for body in log)
    assert any("assigned to" in body for body in log)


def test_leads_rotate_through_the_team(owner, invite, new_api):
    mia = invite(owner, "member", "Mia")
    raj = invite(owner, "member", "Raj")
    owner.ok(owner.patch(f"/users/{owner.user_id}", {"in_lead_rotation": False}))
    anon = new_api()
    for n in range(4):
        body = {**LEAD, "email": f"lead{n}@x.example", "company": f"Co {n}"}
        assert public_post(anon, "acme", body).status_code == 202
    owners = [d["owner"]["name"] for d in owner.ok(owner.get("/deals"))["items"]]
    assert sorted(owners) == ["Mia", "Mia", "Raj", "Raj"]
    assert mia.user_id < raj.user_id


def test_rotation_skips_people_who_left_it(owner, invite, new_api):
    mia = invite(owner, "member", "Mia")
    owner.ok(owner.patch(f"/users/{owner.user_id}", {"in_lead_rotation": False}))
    owner.ok(owner.post(f"/users/{mia.user_id}/deactivate", {}))
    anon = new_api()
    public_post(anon, "acme", LEAD)
    # Nobody left in rotation: the owner catches it.
    assert owner.ok(owner.get("/deals"))["items"][0]["owner"]["id"] == owner.user_id


def test_returning_contact_warms_their_open_deal(owner, new_api, clock):
    anon = new_api()
    public_post(anon, "acme", LEAD)
    deal = owner.ok(owner.get("/deals"))["items"][0]
    owner.ok(owner.post(f"/tasks/{deal['next_step']['id']}/complete", {}))
    clock.advance(days=5)
    again = {**LEAD, "email": "LISA@springfield.example", "message": "Any update?"}
    assert public_post(anon, "acme", again).status_code == 202
    deals = owner.ok(owner.get("/deals"))["items"]
    assert len(deals) == 1
    refreshed = deals[0]
    assert refreshed["attention"]["days_since_activity"] == 0
    assert refreshed["next_step"]["title"] == "Reply to Lisa's new web enquiry"
    assert refreshed["next_step"]["due_date"] == "2027-01-04"


def test_returning_contact_without_open_deal_gets_a_new_one(owner, new_api):
    anon = new_api()
    public_post(anon, "acme", LEAD)
    first = owner.ok(owner.get("/deals"))["items"][0]
    owner.ok(owner.post(f"/deals/{first['id']}/lose", {"reason": "timing"}))
    public_post(anon, "acme", {**LEAD, "company": "springfield elementary"})
    deals = owner.ok(owner.get("/deals"))["items"]
    assert len(deals) == 2
    assert {d["contact"]["id"] for d in deals} == {first["contact"]["id"]}
    assert owner.ok(owner.get("/companies"))["total"] == 1


def test_existing_next_step_is_kept_and_a_reply_task_added(owner, new_api):
    contact = owner.ok(
        owner.post("/contacts", {"first_name": "Lisa", "email": "lisa@springfield.example"}), 201
    )
    deal = make_deal(
        owner, contact_id=contact["id"], next_step={"title": "Visit", "due_date": "2027-01-10"}
    )
    public_post(new_api(), "acme", LEAD)
    refreshed = owner.ok(owner.get(f"/deals/{deal['id']}"))
    assert refreshed["next_step"]["title"] == "Visit"
    tasks = owner.ok(owner.get("/tasks", params={"deal_id": deal["id"]}))
    assert [t["title"] for t in tasks] == ["Reply to Lisa's new web enquiry", "Visit"]


def test_honeypot_and_disabled_form(owner, new_api):
    anon = new_api()
    assert public_post(anon, "acme", {**LEAD, "website": "http://spam.example"}).status_code == 202
    assert owner.ok(owner.get("/deals"))["total"] == 0
    owner.ok(owner.patch("/workspace", {"form_enabled": False}))
    assert public_post(anon, "acme", LEAD).status_code == 404
    assert anon.get("/public/forms/acme").status_code == 404


def test_lead_validation(new_api, owner):
    anon = new_api()
    response = public_post(anon, "acme", {"name": "", "email": "nope"})
    assert response.status_code == 422
    assert {d["field"] for d in response.json()["error"]["details"]} == {"name", "email"}
