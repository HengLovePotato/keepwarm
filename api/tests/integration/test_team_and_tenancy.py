import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.integration.conftest import make_deal


def test_other_workspaces_are_invisible(owner, register):
    other = register("Rival Co")
    deal = make_deal(other, title="Their deal")
    company = other.ok(other.post("/companies", {"name": "Their Co"}), 201)
    assert owner.get(f"/deals/{deal['id']}").status_code == 404
    assert owner.post(f"/deals/{deal['id']}/win").status_code == 404
    assert owner.get(f"/companies/{company['id']}").status_code == 404
    assert owner.ok(owner.get("/deals"))["total"] == 0
    # Can't point your own records at another workspace's rows either.
    assert (
        owner.post("/contacts", {"first_name": "X", "company_id": company["id"]}).status_code == 404
    )
    other_user = other.me["user"]["id"]
    assert owner.post("/deals", {"title": "x", "owner_id": other_user}).status_code == 422


def test_database_refuses_cross_workspace_links(owner, register, db):
    other = register("Rival Co")
    company = other.ok(other.post("/companies", {"name": "Their Co"}), 201)
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO contacts (workspace_id, first_name, company_id) "
                "VALUES (:ws, 'Sneaky', :company)"
            ),
            {"ws": owner.me["workspace"]["id"], "company": company["id"]},
        )
    db.rollback()


def test_members_see_everything_but_change_only_their_own_deals(owner, member):
    deal = make_deal(owner)
    assert member.get(f"/deals/{deal['id']}").status_code == 200
    assert member.patch(f"/deals/{deal['id']}", {"title": "Mine now"}).status_code == 403
    assert member.post(f"/deals/{deal['id']}/win").status_code == 403
    own = make_deal(member)
    assert member.patch(f"/deals/{own['id']}", {"title": "Renamed"}).status_code == 200
    assert member.delete(f"/deals/{own['id']}").status_code == 403
    assert owner.delete(f"/deals/{own['id']}").status_code == 204


def test_only_owner_changes_roles_and_the_last_owner_stays(owner, admin, member):
    assert admin.patch(f"/users/{member.user_id}", {"role": "admin"}).status_code == 403
    promoted = owner.ok(owner.patch(f"/users/{member.user_id}", {"role": "admin"}))
    assert promoted["role"] == "admin"
    last = owner.patch(f"/users/{owner.user_id}", {"role": "member"})
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "last_owner"


def test_people_can_leave_the_lead_rotation_themselves(owner, member):
    me = member.ok(member.patch(f"/users/{member.user_id}", {"in_lead_rotation": False}))
    assert me["in_lead_rotation"] is False
    other = member.patch(f"/users/{owner.user_id}", {"in_lead_rotation": False})
    assert other.status_code == 403


def test_deactivating_needs_a_successor_and_hands_over_open_work(owner, member, admin):
    deal = make_deal(
        member, next_step={"title": "Call back", "due_date": "2027-01-04"}, title="Member deal"
    )
    member.ok(member.post("/tasks", {"title": "Loose end", "due_date": "2027-01-05"}), 201)
    assert member.post(f"/users/{admin.user_id}/deactivate", {}).status_code == 403
    needs = owner.post(f"/users/{member.user_id}/deactivate", {})
    assert needs.status_code == 422
    assert needs.json()["error"]["details"] == {"open_deals": 1, "open_tasks": 2}
    off = owner.ok(
        owner.post(f"/users/{member.user_id}/deactivate", {"reassign_to": admin.user_id})
    )
    assert off["active"] is False
    assert off["in_lead_rotation"] is False
    moved = owner.ok(owner.get(f"/deals/{deal['id']}"))
    assert moved["owner"]["id"] == admin.user_id
    assert moved["next_step"]["assignee"]["id"] == admin.user_id
    assert len(admin.ok(admin.get("/tasks"))) == 2
    # Signed out everywhere, and can't sign back in.
    assert member.get("/auth/me").status_code == 401
    # Deactivated people can't be given work.
    assert owner.post("/deals", {"title": "x", "owner_id": member.user_id}).status_code == 422


def test_cannot_deactivate_yourself(owner):
    response = owner.post(f"/users/{owner.user_id}/deactivate", {})
    assert response.status_code == 409


def test_reactivate(owner, member):
    owner.ok(owner.post(f"/users/{member.user_id}/deactivate", {}))
    back = owner.ok(owner.post(f"/users/{member.user_id}/reactivate"))
    assert back["active"] is True


def test_workspace_settings_need_admin(owner, member):
    assert member.patch("/workspace", {"name": "Hijack"}).status_code == 403
    updated = owner.ok(
        owner.patch("/workspace", {"timezone": "Europe/London", "form_intro": "Hello"})
    )
    assert updated["timezone"] == "Europe/London"
    assert updated["form_intro"] == "Hello"
    assert owner.patch("/workspace", {"timezone": "Nowhere/Land"}).status_code == 422
    assert owner.ok(owner.get("/auth/me"))["today"] == "2026-12-30"


def test_today_follows_the_workspace_time_zone(owner, clock):
    from datetime import datetime

    clock.set(datetime.fromisoformat("2026-12-30T23:30:00+08:00"))
    assert owner.ok(owner.get("/auth/me"))["today"] == "2026-12-30"
    owner.ok(owner.patch("/workspace", {"timezone": "Pacific/Auckland"}))
    assert owner.ok(owner.get("/auth/me"))["today"] == "2026-12-31"


def test_list_users(owner, member):
    users = owner.ok(owner.get("/users"))
    assert {u["name"] for u in users} >= {"Mia Member"}
    assert all("password_hash" not in u for u in users)
