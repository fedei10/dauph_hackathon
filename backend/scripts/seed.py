"""Idempotent development seed.

    uv run python -m scripts.seed --clerk-user-id user_XXXXXXXX

Every row has a deterministic id (uuid5) and is inserted with ON CONFLICT DO NOTHING, so
running it again changes nothing and never moves a tile a caregiver has since edited.
Pass your own Clerk user id (Clerk Dashboard → Users, or `clerk_user_id` from
GET /api/v1/auth/me) so the synthetic child "Adam" shows up in your account.
"""

import argparse
import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    BoardTile,
    ChildAccess,
    ChildAccessRole,
    ChildProfile,
    CommunicationBoard,
    Pictogram,
    User,
    Vocabulary,
)
from app.schemas.event import EventCreate
from app.services.event_service import ingest_events
from scripts.seed_data import (
    ADAM,
    DERJA_STARTER_WORDS,
    EXAMPLE_EVENTS,
    PLACEHOLDER_LICENSE,
    PLACEHOLDER_SOURCE,
)

SEED_NAMESPACE = uuid.UUID("6f1d3c2a-9b8e-4f7d-a6c5-0e1f2a3b4c5d")
DEFAULT_SEED_CLERK_USER_ID = "user_seed_demo_caregiver"
EVENT_BASE_TIME = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def seed_id(key: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, key)


async def _insert_ignore(session: AsyncSession, model: Any, rows: list[dict[str, Any]]) -> None:
    if rows:
        await session.execute(insert(model).values(rows).on_conflict_do_nothing())


async def seed(session: AsyncSession, clerk_user_id: str = DEFAULT_SEED_CLERK_USER_ID) -> dict[str, Any]:
    # 1. Placeholder pictogram catalog.
    await _insert_ignore(
        session,
        Pictogram,
        [
            {
                "id": seed_id(f"pictogram:{slug}"),
                "slug": slug,
                "label": gloss,
                "language": "en",
                "glyph": glyph,
                "image_path": None,
                "alt_text": f"Placeholder symbol for '{gloss}'",
                "keywords": keywords,
                "source": PLACEHOLDER_SOURCE,
                "license": PLACEHOLDER_LICENSE,
                "is_default": True,
                "can_delete": False,
            }
            for _, _, gloss, _, slug, glyph, keywords in DERJA_STARTER_WORDS
        ],
    )
    slugs = [w[4] for w in DERJA_STARTER_WORDS]
    pictogram_ids = dict(
        (await session.execute(select(Pictogram.slug, Pictogram.id).where(Pictogram.slug.in_(slugs)))).all()
    )

    # 2. Shared default vocabulary (usable on any child's board; seeds new starter boards too).
    await _insert_ignore(
        session,
        Vocabulary,
        [
            {
                "id": seed_id(f"vocabulary:aeb:{text}"),
                "child_id": None,
                "text": text,
                "transliteration": translit,
                "gloss_en": gloss,
                "language": "aeb",
                "category": category,
                "pictogram_id": pictogram_ids.get(slug),
                "sort_order": order,
                "is_default": True,
                "can_delete": False,
            }
            for order, (text, translit, gloss, category, slug, _, _) in enumerate(DERJA_STARTER_WORDS)
        ],
    )
    texts = [w[0] for w in DERJA_STARTER_WORDS]
    vocabulary_ids = dict(
        (
            await session.execute(
                select(Vocabulary.text, Vocabulary.id).where(
                    Vocabulary.child_id.is_(None),
                    Vocabulary.language == "aeb",
                    Vocabulary.text.in_(texts),
                )
            )
        ).all()
    )

    # 3. Caregiver (a Clerk identity; no credentials stored).
    await session.execute(
        insert(User)
        .values(id=seed_id(f"user:{clerk_user_id}"), clerk_user_id=clerk_user_id)
        .on_conflict_do_nothing()
    )
    user = await session.scalar(select(User).where(User.clerk_user_id == clerk_user_id))
    assert user is not None

    # 4. Synthetic child Adam, owned by the caregiver.
    child_id = seed_id("child:adam")
    await _insert_ignore(session, ChildProfile, [{"id": child_id, "created_by_user_id": user.id, **ADAM}])
    await _insert_ignore(
        session,
        ChildAccess,
        [
            {
                "id": seed_id(f"child_access:adam:{clerk_user_id}"),
                "child_id": child_id,
                "user_id": user.id,
                "role": ChildAccessRole.OWNER,
                "granted_by_user_id": user.id,
            }
        ],
    )

    # 5. Adam's default board with the 24 Derja tiles at fixed positions.
    board_id = seed_id("board:adam:default")
    await _insert_ignore(
        session,
        CommunicationBoard,
        [
            {
                "id": board_id,
                "child_id": child_id,
                "name": "Adam — Derja starter board",
                "description": "24 core Tunisian Derja words",
                "language": "aeb",
                "grid_rows": 4,
                "grid_cols": 6,
                "is_default": True,
                "can_delete": False,
            }
        ],
    )
    await _insert_ignore(
        session,
        BoardTile,
        [
            {
                "id": seed_id(f"tile:adam:{position}"),
                "board_id": board_id,
                "vocabulary_id": vocabulary_ids[text],
                "position": position,
            }
            for position, (text, *_rest) in enumerate(DERJA_STARTER_WORDS)
        ],
    )
    await session.commit()

    # 6. Example events, through the real ingestion service (idempotent by client_event_id).
    tiles_by_position = dict(
        (
            await session.execute(
                select(BoardTile.position, BoardTile.id).where(
                    BoardTile.board_id == board_id, BoardTile.deleted_at.is_(None)
                )
            )
        ).all()
    )
    events = [
        EventCreate(
            client_event_id=f"seed-adam-{n:03d}",
            child_id=child_id,
            event_type=event_type,
            occurred_at=EVENT_BASE_TIME + timedelta(minutes=minutes),
            board_id=board_id,
            tile_id=tiles_by_position.get(position) if position is not None else None,
            device_id="seed-device",
            payload=payload,
        )
        for n, (event_type, position, minutes, payload) in enumerate(EXAMPLE_EVENTS, start=1)
        if position is None or position in tiles_by_position
    ]
    results = await ingest_events(session, user, events)

    return {
        "clerk_user_id": clerk_user_id,
        "child_id": child_id,
        "board_id": board_id,
        "pictograms": len(pictogram_ids),
        "vocabulary": len(vocabulary_ids),
        "tiles": len(tiles_by_position),
        "events_new": sum(not r.duplicate for r in results),
        "events_duplicate": sum(r.duplicate for r in results),
    }


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--clerk-user-id",
        default=os.environ.get("SEED_CLERK_USER_ID", DEFAULT_SEED_CLERK_USER_ID),
        help="Clerk user id that will own the synthetic child (default: $SEED_CLERK_USER_ID or a demo id)",
    )
    args = parser.parse_args()

    from app.db.session import SessionLocal, engine

    async with SessionLocal() as session:
        summary = await seed(session, args.clerk_user_id)
    await engine.dispose()
    for key, value in summary.items():
        print(f"{key:>17}: {value}")


if __name__ == "__main__":
    asyncio.run(_main())
