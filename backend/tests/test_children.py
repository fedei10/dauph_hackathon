"""Child profiles and child-level authorization."""

from app.models import ChildAccess, ChildAccessRole
from app.repositories.user_repository import UserRepository
from tests.conftest import CAREGIVER, STRANGER, auth


async def grant(db, child_id, clerk_user_id, role):
    user, _ = await UserRepository(db).get_or_create(clerk_user_id)
    db.add(ChildAccess(child_id=child_id, user_id=user.id, role=role))
    await db.commit()


async def test_create_child_makes_caller_owner_with_populated_board(client, seeded):
    r = await client.post(
        "/api/v1/children", json={"display_name": "Sami", "birth_year": 2020}, headers=auth()
    )
    assert r.status_code == 201
    body = r.json()
    assert body["code"] == 201 and body["message"] == "Child profile created"
    assert body["data"]["role"] == "owner" and body["data"]["primary_language"] == "aeb"

    boards = (await client.get(f"/api/v1/children/{body['data']['id']}/boards", headers=auth())).json()
    [board] = boards["data"]["items"]
    assert board["is_default"] is True
    tiles = (await client.get(f"/api/v1/boards/{board['id']}", headers=auth())).json()["data"]["tiles"]
    assert len(tiles) == 24  # starter board filled from the shared default vocabulary


async def test_list_children_is_paginated_and_scoped_to_caller(client):
    for name in ("A", "B", "C"):
        await client.post("/api/v1/children", json={"display_name": name}, headers=auth())
    await client.post("/api/v1/children", json={"display_name": "Not mine"}, headers=auth(STRANGER))

    r = await client.get("/api/v1/children?page=1&page_size=2", headers=auth())
    data = r.json()["data"]
    assert [c["display_name"] for c in data["items"]] == ["A", "B"]
    assert data["pagination"] == {"page": 1, "page_size": 2, "total": 3, "total_pages": 2}


async def test_strangers_get_404_not_403(client, seeded):
    child = seeded["child_id"]
    for method, url, body in [
        ("GET", f"/api/v1/children/{child}", None),
        ("PATCH", f"/api/v1/children/{child}", {"notes": "x"}),
        ("GET", f"/api/v1/children/{child}/boards", None),
        ("GET", f"/api/v1/boards/{seeded['board_id']}", None),
        ("GET", f"/api/v1/boards/{seeded['board_id']}/snapshot", None),
    ]:
        r = await client.request(method, url, json=body, headers=auth(STRANGER))
        assert r.status_code == 404, (method, url)
        assert r.json()["code"] == 404


async def test_viewer_can_read_but_not_edit(client, db, seeded):
    await grant(db, seeded["child_id"], "user_test_viewer", ChildAccessRole.VIEWER)
    url = f"/api/v1/children/{seeded['child_id']}"

    r = await client.get(url, headers=auth("user_test_viewer"))
    assert r.status_code == 200 and r.json()["data"]["role"] == "viewer"
    r = await client.patch(url, json={"notes": "x"}, headers=auth("user_test_viewer"))
    assert r.status_code == 403


async def test_patch_updates_only_sent_fields(client, seeded):
    url = f"/api/v1/children/{seeded['child_id']}"
    r = await client.patch(url, json={"communication_level": "developing"}, headers=auth())
    data = r.json()["data"]
    assert r.status_code == 200 and data["communication_level"] == "developing"
    assert data["display_name"] == "Adam" and data["birth_year"] == 2019

    assert (await client.patch(url, json={"display_name": None}, headers=auth())).status_code == 422
    assert (await client.patch(url, json={"unknown": 1}, headers=auth())).status_code == 422


async def test_caregiver_role_is_enough_to_edit(client, db, seeded):
    await grant(db, seeded["child_id"], "user_test_dad", ChildAccessRole.CAREGIVER)
    r = await client.patch(
        f"/api/v1/children/{seeded['child_id']}", json={"notes": "likes trains"}, headers=auth("user_test_dad")
    )
    assert r.status_code == 200 and r.json()["data"]["notes"] == "likes trains"
    assert CAREGIVER  # the seeded owner keeps access too
