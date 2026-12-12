import json

import pytest

from app.ai_engineering.resources import ready
from app.core.config import settings
from scripts.import_symbols import load
from tests.conftest import auth


async def test_manifest_rights_and_changed_asset(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    asset = tmp_path / "pictograms" / "help_001.svg"
    asset.parent.mkdir()
    asset.write_text("<svg/>")
    item = {
        "external_id": "help_001",
        "label_derja": "عاوني",
        "label_ar": "مساعدة",
        "label_fr": "aide-moi",
        "label_en": "help me",
        "keywords": ["assist"],
        "category": "action",
        "image_path": "pictograms/help_001.svg",
        "creator": "test",
        "license": None,
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([item]))
    await load(manifest)
    with pytest.raises(ValueError):
        await load(manifest, True)

    async def search(term):
        r = await client.get("/api/v1/pictograms/search", params={"q": term}, headers=auth())
        [symbol] = r.json()["data"]["items"]
        return symbol

    assert not ready(await search("عاوني"))
    item["license"] = "test-only"
    manifest.write_text(json.dumps([item]))
    await load(manifest, True)
    for term in ["عاوني", "مساعدة", "aide-moi", "help me", "assist", "action"]:
        assert ready(await search(term))
    symbol = await search("help me")
    url = f"/api/v1/pictograms/{symbol['id']}/image"
    assert (await client.get(url)).status_code == 401
    assert (await client.get(url, headers=auth())).content == b"<svg/>"
    asset.write_text("<svg>replacement</svg>")
    assert not ready(symbol)
    assert (await client.get(url, headers=auth())).status_code == 404
