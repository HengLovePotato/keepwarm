from tests.integration.conftest import make_deal, stage_ids


def test_admin_adds_renames_and_reorders_stages(owner):
    new = owner.ok(
        owner.post("/stages", {"name": "Verbal yes", "probability": 90, "rot_days": 3}), 201
    )
    assert new["position"] == 4
    renamed = owner.ok(owner.patch(f"/stages/{new['id']}", {"name": "Verbal", "rot_days": 2}))
    assert (renamed["name"], renamed["rot_days"], renamed["probability"]) == ("Verbal", 2, 90)
    ids = stage_ids(owner)
    reordered = owner.ok(owner.put("/stages/order", {"ids": list(reversed(ids))}))
    assert [s["id"] for s in reordered] == list(reversed(ids))
    assert [s["position"] for s in reordered] == [0, 1, 2, 3, 4]


def test_reorder_must_list_every_stage_once(owner):
    ids = stage_ids(owner)
    assert owner.put("/stages/order", {"ids": ids[:-1]}).status_code == 422
    assert owner.put("/stages/order", {"ids": [*ids[:-1], ids[0]]}).status_code == 422


def test_stage_names_are_unique_ignoring_case(owner):
    response = owner.post("/stages", {"name": "lead", "probability": 5, "rot_days": 5})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "stage_name_taken"


def test_stage_validation(owner):
    assert (
        owner.post("/stages", {"name": "X", "probability": 101, "rot_days": 5}).status_code == 422
    )
    assert owner.post("/stages", {"name": "X", "probability": 50, "rot_days": 0}).status_code == 422


def test_members_cannot_change_the_pipeline(member):
    ids = stage_ids(member)
    assert member.post("/stages", {"name": "X", "probability": 5, "rot_days": 5}).status_code == 403
    assert member.patch(f"/stages/{ids[0]}", {"name": "Y"}).status_code == 403
    assert member.delete(f"/stages/{ids[0]}").status_code == 403


def test_delete_stage_only_when_unused_and_positions_close_up(owner):
    ids = stage_ids(owner)
    make_deal(owner, stage_id=ids[1])
    in_use = owner.delete(f"/stages/{ids[1]}")
    assert in_use.status_code == 409
    assert in_use.json()["error"]["details"] == {"deal_count": 1}
    assert owner.delete(f"/stages/{ids[2]}").status_code == 204
    left = owner.ok(owner.get("/stages"))
    assert [s["id"] for s in left] == [ids[0], ids[1], ids[3]]
    assert [s["position"] for s in left] == [0, 1, 2]
    assert left[1]["open_count"] == 1


def test_cannot_delete_the_last_stage(owner):
    ids = stage_ids(owner)
    for stage_id in ids[1:]:
        assert owner.delete(f"/stages/{stage_id}").status_code == 204
    assert owner.delete(f"/stages/{ids[0]}").status_code == 409
