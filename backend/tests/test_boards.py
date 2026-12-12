"""Board retrieval, snapshot, stable tile positions and vocabulary consistency."""

import pytest
from sqlalchemy import select

from app.core.exceptions import ConflictError, UnprocessableError
from app.models import ChildProfile, CommunicationBoard, Vocabulary
from app.schemas.vocabulary import VocabularyCreate
from app.services import board_service
from scripts.seed import seed
from scripts.seed_data import DERJA_STARTER_WORDS, PLACEHOLDER_SOURCE
from tests.conftest import CAREGIVER, auth


async def layout(client, board_id) -> dict[int, str]:
    r = await client.get(f"/api/v1/boards/{board_id}", headers=auth())
    assert r.status_code == 200
    return {t["position"]: t["id"] for t in r.json()["data"]["tiles"]}


async def test_board_and_snapshot_render_24_derja_tiles(client, seeded):
    board = (await client.get(f"/api/v1/boards/{seeded['board_id']}", headers=auth())).json()["data"]
    assert (board["grid_rows"], board["grid_cols"]) == (4, 6)
    assert [(t["position"], t["row"], t["col"]) for t in board["tiles"][:7]] == [
        (0, 0, 0), (1, 0, 1), (2, 0, 2), (3, 0, 3), (4, 0, 4), (5, 0, 5), (6, 1, 0)
    ]

    r = await client.get(f"/api/v1/boards/{seeded['board_id']}/snapshot", headers=auth())
    snap = r.json()["data"]
    assert r.status_code == 200 and len(snap["tiles"]) == 24
    assert [t["text"] for t in snap["tiles"]] == [w[0] for w in DERJA_STARTER_WORDS]
    assert all(t["label"] == t["text"] for t in snap["tiles"])
    for t in snap["tiles"]:
        assert t["pictogram"]["source"] == PLACEHOLDER_SOURCE
        assert "Not from a licensed" in t["pictogram"]["license"]
        assert t["pictogram"]["image_path"] is None  # no fabricated URLs


async def test_tiles_never_move_when_others_are_removed_or_added(client, db, seeded):
    board = await db.get(CommunicationBoard, seeded["board_id"])
    before = await layout(client, board.id)

    await board_service.remove_tile(db, board, before[5])
    after_remove = await layout(client, board.id)
    assert 5 not in after_remove  # a gap, not a reflow
    assert after_remove == {p: tid for p, tid in before.items() if p != 5}

    word = Vocabulary(child_id=seeded["child_id"], text="كرهبة", transliteration="karhba", gloss_en="car")
    db.add(word)
    await db.commit()
    tile = await board_service.add_tile(db, board, word.id)
    assert tile.position == 5  # fills the first free slot
    after_add = await layout(client, board.id)
    assert {p: t for p, t in after_add.items() if p != 5} == after_remove

    with pytest.raises(ConflictError, match="never moved automatically"):
        await board_service.add_tile(db, board, word.id, position=0)
    assert await layout(client, board.id) == after_add
    assert board.version == 3  # one bump per change, so clients can refresh caches


async def test_reseeding_does_not_move_edited_tiles(client, db, seeded):
    board = await db.get(CommunicationBoard, seeded["board_id"])
    before = await layout(client, board.id)
    await board_service.remove_tile(db, board, before[0])

    summary = await seed(db, CAREGIVER)
    assert summary["events_new"] == 0
    after = await layout(client, board.id)
    assert after == {p: t for p, t in before.items() if p != 0}


async def test_board_full_is_a_conflict_not_a_reflow(db, seeded):
    board = await db.get(CommunicationBoard, seeded["board_id"])
    extra = Vocabulary(child_id=seeded["child_id"], text="زربية", gloss_en="carpet")
    db.add(extra)
    await db.commit()
    with pytest.raises(ConflictError, match="full"):
        await board_service.add_tile(db, board, extra.id)


async def test_vocabulary_consistency(db, seeded):
    board = await db.get(CommunicationBoard, seeded["board_id"])
    other_child = ChildProfile(display_name="Lina")
    db.add(other_child)
    await db.flush()
    foreign = Vocabulary(child_id=other_child.id, text="قطوس", gloss_en="cat")
    db.add(foreign)
    await db.commit()

    with pytest.raises(UnprocessableError, match="another child"):
        await board_service.add_tile(db, board, foreign.id)

    # Every tile on Adam's board uses shared vocabulary or Adam's own.
    tiles = await board_service.TileRepository(db).live_tiles(board.id, with_vocabulary=True)
    assert all(t.vocabulary.child_id in (None, seeded["child_id"]) for t in tiles)
    # Shared text is unique per language, even with NULL child_id (NULLS NOT DISTINCT).
    from app.services.vocabulary_service import create_vocabulary

    with pytest.raises(Exception, match="uq_vocabulary_child_id_language_text"):
        await create_vocabulary(db, VocabularyCreate(text=DERJA_STARTER_WORDS[0][0]))
    await db.rollback()
    shared = await db.scalars(select(Vocabulary).where(Vocabulary.child_id.is_(None)))
    assert len(shared.all()) == 24


async def test_pictogram_search(client, seeded):
    r = await client.get("/api/v1/pictograms/search?q=water", headers=auth())
    items = r.json()["data"]["items"]
    assert r.status_code == 200 and items[0]["slug"] == "water"

    r = await client.get("/api/v1/pictograms/search?q=thirsty", headers=auth())
    assert {p["slug"] for p in r.json()["data"]["items"]} == {"water", "drink"}  # keyword match

    r = await client.get("/api/v1/pictograms/search?q=100%25", headers=auth())
    assert r.json()["data"]["items"] == []  # % is matched literally, not as a wildcard

    assert (await client.get("/api/v1/pictograms/search?q=water")).status_code == 401
