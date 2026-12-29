from tests.integration.conftest import make_deal


def test_company_domain_is_normalised_and_unique(owner):
    company = owner.ok(
        owner.post("/companies", {"name": "Globex", "domain": "https://www.Globex.example/about"}),
        201,
    )
    assert company["domain"] == "globex.example"
    assert company["owner"]["id"] == owner.user_id
    clash = owner.post("/companies", {"name": "GLOBEX"})
    assert clash.status_code == 409
    assert clash.json()["error"]["details"] == {"existing_id": company["id"]}
    domain_clash = owner.post("/companies", {"name": "Other", "domain": "globex.example"})
    assert domain_clash.json()["error"]["code"] == "company_domain_taken"
    assert owner.post("/companies", {"name": "Bad", "domain": "not a domain"}).status_code == 422


def test_company_counts_and_search(owner):
    company = owner.ok(owner.post("/companies", {"name": "Kopi Kita"}), 201)
    contact = owner.ok(
        owner.post("/contacts", {"first_name": "Farid", "company_id": company["id"]}), 201
    )
    make_deal(owner, contact_id=contact["id"], value_cents=500_00)
    make_deal(owner, contact_id=contact["id"], value_cents=250_00)
    detail = owner.ok(owner.get(f"/companies/{company['id']}"))
    assert (detail["contact_count"], detail["open_deal_count"], detail["open_cents"]) == (
        1,
        2,
        750_00,
    )
    owner.ok(owner.post("/companies", {"name": "Bangsar Bakehouse"}), 201)
    found = owner.ok(owner.get("/companies", params={"q": "kopi"}))
    assert [c["name"] for c in found["items"]] == ["Kopi Kita"]


def test_contact_email_is_unique_ignoring_case(owner):
    owner.ok(owner.post("/contacts", {"first_name": "Ann", "email": "ann@x.example"}), 201)
    clash = owner.post("/contacts", {"first_name": "Annie", "email": "ANN@x.example"})
    assert clash.status_code == 409
    assert clash.json()["error"]["code"] == "contact_email_taken"
    blank = owner.ok(owner.post("/contacts", {"first_name": "No", "email": ""}), 201)
    assert blank["email"] is None
    assert owner.post("/contacts", {"first_name": "Bad", "email": "nope"}).status_code == 422


def test_contact_search_covers_name_email_phone_and_company(owner):
    company = owner.ok(owner.post("/companies", {"name": "Sunway Dental"}), 201)
    owner.ok(
        owner.post(
            "/contacts",
            {"first_name": "Priya", "last_name": "Nair", "company_id": company["id"]},
        ),
        201,
    )
    owner.ok(owner.post("/contacts", {"first_name": "Kevin", "phone": "+60 17-220 4411"}), 201)
    for query, expected in (
        ("priya nair", ["Priya Nair"]),
        ("dental", ["Priya Nair"]),
        ("220 4411", ["Kevin"]),
    ):
        found = owner.ok(owner.get("/contacts", params={"q": query}))
        assert [c["full_name"] for c in found["items"]] == expected
    by_company = owner.ok(owner.get("/contacts", params={"company_id": company["id"]}))
    assert by_company["total"] == 1


def test_update_contact(owner):
    contact = owner.ok(owner.post("/contacts", {"first_name": "Old", "phone": "1"}), 201)
    updated = owner.ok(
        owner.patch(
            f"/contacts/{contact['id']}", {"first_name": "New", "phone": None, "title": "CEO"}
        )
    )
    assert (updated["full_name"], updated["phone"], updated["title"]) == ("New", None, "CEO")


def test_duplicates_are_suggested_with_reasons(owner):
    a = owner.ok(
        owner.post(
            "/contacts",
            {"first_name": "Marcus", "last_name": "Lee", "email": "marcus.lee@gmail.com"},
        ),
        201,
    )
    b = owner.ok(
        owner.post(
            "/contacts",
            {
                "first_name": "marcus",
                "last_name": "LEE",
                "email": "marcuslee+events@gmail.com",
                "phone": "011-1010 2020",
            },
        ),
        201,
    )
    owner.ok(owner.post("/contacts", {"first_name": "Someone", "last_name": "Else"}), 201)
    dupes = owner.ok(owner.get("/contacts/duplicates"))
    assert len(dupes) == 1
    assert (dupes[0]["first"]["id"], dupes[0]["second"]["id"]) == (a["id"], b["id"])
    assert dupes[0]["reasons"] == ["same_email", "same_name"]


def test_merge_moves_everything_and_fills_gaps(owner):
    company = owner.ok(owner.post("/companies", {"name": "Kopi Kita"}), 201)
    keep = owner.ok(
        owner.post(
            "/contacts",
            {"first_name": "Farid", "last_name": "Ismail", "notes": "Prefers WhatsApp"},
        ),
        201,
    )
    fold = owner.ok(
        owner.post(
            "/contacts",
            {
                "first_name": "Farid",
                "last_name": "Ismail",
                "email": "farid@kopikita.example",
                "phone": "012 345 6789",
                "company_id": company["id"],
                "notes": "Met at the expo",
            },
        ),
        201,
    )
    deal = make_deal(owner, contact_id=fold["id"])
    owner.ok(
        owner.post("/activities", {"kind": "call", "body": "Hi", "contact_id": fold["id"]}), 201
    )
    task = owner.ok(
        owner.post(
            "/tasks", {"title": "Ring Farid", "due_date": "2027-01-04", "contact_id": fold["id"]}
        ),
        201,
    )
    merged = owner.ok(owner.post(f"/contacts/{keep['id']}/merge", {"other_id": fold["id"]}))
    assert merged["email"] == "farid@kopikita.example"
    assert merged["phone"] == "012 345 6789"
    assert merged["company"]["name"] == "Kopi Kita"
    assert merged["notes"] == "Prefers WhatsApp\n\nMet at the expo"
    assert merged["open_deal_count"] == 1
    assert owner.get(f"/contacts/{fold['id']}").status_code == 404
    assert owner.ok(owner.get(f"/deals/{deal['id']}"))["contact"]["id"] == keep["id"]
    tasks = owner.ok(owner.get("/tasks", params={"contact_id": keep["id"]}))
    assert [t["id"] for t in tasks] == [task["id"]]
    log = [a["body"] for a in owner.ok(owner.get("/activities", params={"contact_id": keep["id"]}))]
    assert "Merged contact Farid Ismail (farid@kopikita.example) into this one" in log
    assert "Hi" in log
    assert owner.ok(owner.get("/contacts/duplicates")) == []


def test_merge_rules(owner, member):
    a = owner.ok(owner.post("/contacts", {"first_name": "A"}), 201)
    b = owner.ok(owner.post("/contacts", {"first_name": "B"}), 201)
    assert member.post(f"/contacts/{a['id']}/merge", {"other_id": b["id"]}).status_code == 403
    assert owner.post(f"/contacts/{a['id']}/merge", {"other_id": a["id"]}).status_code == 422
    assert owner.post(f"/contacts/{a['id']}/merge", {"other_id": 9999}).status_code == 404


def test_deleting_a_contact_keeps_its_deals(owner, member):
    contact = owner.ok(owner.post("/contacts", {"first_name": "Gone"}), 201)
    deal = make_deal(owner, contact_id=contact["id"])
    owner.ok(
        owner.post("/activities", {"kind": "note", "body": "x", "contact_id": contact["id"]}), 201
    )
    assert member.delete(f"/contacts/{contact['id']}").status_code == 403
    assert owner.delete(f"/contacts/{contact['id']}").status_code == 204
    assert owner.ok(owner.get(f"/deals/{deal['id']}"))["contact"] is None


def test_deleting_a_company_keeps_people_and_deals(owner):
    company = owner.ok(owner.post("/companies", {"name": "Closing Down"}), 201)
    contact = owner.ok(
        owner.post("/contacts", {"first_name": "Staff", "company_id": company["id"]}), 201
    )
    deal = make_deal(owner, company_id=company["id"])
    owner.ok(
        owner.post("/activities", {"kind": "note", "body": "x", "company_id": company["id"]}), 201
    )
    assert owner.delete(f"/companies/{company['id']}").status_code == 204
    assert owner.ok(owner.get(f"/contacts/{contact['id']}"))["company"] is None
    assert owner.ok(owner.get(f"/deals/{deal['id']}"))["company"] is None
