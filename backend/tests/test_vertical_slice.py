"""Acceptance criterion for this phase: an authenticated caregiver creates a child profile,
retrieves a populated communication board and records communication events via FastAPI."""

from tests.conftest import auth


async def test_caregiver_creates_child_gets_board_and_records_events(client, seeded):
    headers = auth("user_new_caregiver")

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["data"]["children"] == []

    created = await client.post("/api/v1/children", json={"display_name": "Yasmine"}, headers=headers)
    assert created.status_code == 201
    child_id = created.json()["data"]["id"]

    boards = await client.get(f"/api/v1/children/{child_id}/boards", headers=headers)
    board_id = boards.json()["data"]["items"][0]["id"]
    snapshot = await client.get(f"/api/v1/boards/{board_id}/snapshot", headers=headers)
    tiles = snapshot.json()["data"]["tiles"]
    assert len(tiles) == 24 and tiles[0]["text"] == "نحب"

    tap = lambda i, n: {
        "client_event_id": f"yasmine-{n}",
        "child_id": child_id,
        "event_type": "tile_tap",
        "occurred_at": "2026-12-12T10:00:00Z",
        "tile_id": tiles[i]["tile_id"],
    }
    single = await client.post("/api/v1/events", json=tap(0, 1), headers=headers)
    batch = await client.post(
        "/api/v1/events/batch", json={"events": [tap(0, 1), tap(11, 2)]}, headers=headers
    )
    assert single.status_code == 201
    assert batch.json()["data"]["accepted"] == 1 and batch.json()["data"]["duplicates"] == 1
