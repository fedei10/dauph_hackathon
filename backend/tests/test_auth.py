"""Clerk authentication: tokens are verified by the Clerk SDK, users provisioned on first call."""

import pytest
from sqlalchemy import func, select

from app.models import User
from tests.conftest import CAREGIVER, OTHER_KEY, auth, make_token


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": f"Bearer {make_token(CAREGIVER, key=OTHER_KEY)}"},  # wrong signer
        {"Authorization": f"Bearer {make_token(CAREGIVER, azp='https://evil.example')}"},
        {"Authorization": f"Bearer {make_token(CAREGIVER, expires_in=-60)}"},
    ],
    ids=["missing", "garbage", "wrong-key", "wrong-azp", "expired"],
)
async def test_rejects_invalid_tokens(client, headers):
    r = await client.get("/api/v1/auth/me", headers=headers)
    assert r.status_code == 401
    assert r.json()["code"] == 401 and r.json()["data"] is None
    assert r.headers["www-authenticate"] == "Bearer"


async def test_me_provisions_local_user_once(client, db):
    first = await client.get("/api/v1/auth/me", headers=auth("user_new_person"))
    second = await client.get("/api/v1/auth/me", headers=auth("user_new_person"))
    assert first.status_code == second.status_code == 200
    body = first.json()
    assert body["code"] == 200 and body["message"] == "OK"
    assert body["data"]["user"]["clerk_user_id"] == "user_new_person"
    assert body["data"]["user"]["id"] == second.json()["data"]["user"]["id"]
    assert await db.scalar(select(func.count()).select_from(User)) == 1


async def test_me_lists_accessible_children(client, seeded):
    r = await client.get("/api/v1/auth/me", headers=auth())
    assert r.json()["data"]["children"] == [
        {"child_id": str(seeded["child_id"]), "display_name": "Adam", "role": "owner"}
    ]
