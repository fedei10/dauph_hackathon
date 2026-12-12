"""Communication event ingestion: deduplication, consistency checks, authorization."""

from sqlalchemy import func, select

from app.models import ChildAccessRole, CommunicationEvent
from tests.conftest import STRANGER, auth
from tests.test_children import grant


def event(seeded, cid, **extra):
    return {
        "client_event_id": cid,
        "child_id": str(seeded["child_id"]),
        "event_type": "tile_tap",
        "occurred_at": "2026-12-12T09:15:00+01:00",
        **extra,
    }


async def count(db) -> int:
    return await db.scalar(select(func.count()).select_from(CommunicationEvent))


async def first_tile(client, seeded) -> dict:
    r = await client.get(f"/api/v1/boards/{seeded['board_id']}", headers=auth())
    return r.json()["data"]["tiles"][0]


async def test_single_event_is_idempotent(client, db, seeded):
    baseline = await count(db)
    tile = await first_tile(client, seeded)
    body = event(seeded, "dev-1", tile_id=tile["id"])

    first = await client.post("/api/v1/events", json=body, headers=auth())
    retry = await client.post("/api/v1/events", json=body, headers=auth())
    assert first.status_code == 201 and first.json()["data"]["duplicate"] is False
    assert retry.status_code == 200 and retry.json()["data"]["duplicate"] is True
    assert retry.json()["data"]["id"] == first.json()["data"]["id"]
    assert await count(db) == baseline + 1

    stored = await db.get(CommunicationEvent, first.json()["data"]["id"])
    # board and vocabulary are filled from the tile; time is normalized to UTC
    assert str(stored.board_id) == str(seeded["board_id"])
    assert str(stored.vocabulary_id) == tile["vocabulary_id"]
    assert stored.occurred_at.isoformat() == "2026-12-12T08:15:00+00:00"


async def test_batch_reports_duplicates_within_and_across_requests(client, db, seeded):
    await client.post("/api/v1/events", json=event(seeded, "old"), headers=auth())
    baseline = await count(db)

    r = await client.post(
        "/api/v1/events/batch",
        json={"events": [event(seeded, "new"), event(seeded, "new"), event(seeded, "old")]},
        headers=auth(),
    )
    data = r.json()["data"]
    assert r.status_code == 200
    assert (data["accepted"], data["duplicates"]) == (1, 2)
    assert [x["duplicate"] for x in data["results"]] == [False, True, True]
    assert data["results"][0]["id"] == data["results"][1]["id"]
    assert await count(db) == baseline + 1


async def test_seed_events_are_deduplicated_on_reseed(seeded):
    assert seeded["events_new"] == 8 and seeded["events_duplicate"] == 0


async def test_batch_is_all_or_nothing_on_inconsistent_reference(client, db, seeded):
    other = await client.post("/api/v1/children", json={"display_name": "Lina"}, headers=auth())
    other_id = other.json()["data"]["id"]
    other_board = (await client.get(f"/api/v1/children/{other_id}/boards", headers=auth())).json()
    other_tile = (
        await client.get(f"/api/v1/boards/{other_board['data']['items'][0]['id']}", headers=auth())
    ).json()["data"]["tiles"][0]
    baseline = await count(db)

    r = await client.post(
        "/api/v1/events/batch",
        json={"events": [event(seeded, "ok"), event(seeded, "bad", tile_id=other_tile["id"])]},
        headers=auth(),
    )
    assert r.status_code == 422
    assert r.json()["data"] == {"index": 1}
    assert "another child" in r.json()["message"]
    assert await count(db) == baseline


async def test_event_authorization(client, db, seeded):
    r = await client.post("/api/v1/events", json=event(seeded, "x"), headers=auth(STRANGER))
    assert r.status_code == 404

    await grant(db, seeded["child_id"], "user_test_viewer", ChildAccessRole.VIEWER)
    r = await client.post("/api/v1/events", json=event(seeded, "x"), headers=auth("user_test_viewer"))
    assert r.status_code == 403

    await grant(db, seeded["child_id"], "user_test_slp", ChildAccessRole.THERAPIST)
    r = await client.post("/api/v1/events", json=event(seeded, "x"), headers=auth("user_test_slp"))
    assert r.status_code == 201


async def test_event_validation(client, seeded):
    naive = event(seeded, "n", occurred_at="2026-12-12T09:15:00")
    r = await client.post("/api/v1/events", json=naive, headers=auth())
    assert r.status_code == 422 and r.json()["message"] == "Validation failed"

    r = await client.post("/api/v1/events/batch", json={"events": []}, headers=auth())
    assert r.status_code == 422
