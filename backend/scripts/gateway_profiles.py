"""Create missing Kelma-only chains from local probe results and verify membership."""

import os
from collections import defaultdict

import httpx
from dotenv import dotenv_values

from app.ai_engineering import gateway
from app.core.config import settings


def configure(client, registry):
    models = defaultdict(list)
    for row in client.get("models").raise_for_status().json():
        if row["enabled"] and row["platform"] != "groq":
            models[row["platform"] + "/" + row["modelId"]].append(row["id"])
    profiles = {p["name"].lower(): p for p in client.get("profiles").raise_for_status().json()}
    registry.profiles.clear()
    for name in sorted(set(gateway.PROFILE.values())):
        required = set.union(
            *(gateway.REQUIRED[k] for k, v in gateway.PROFILE.items() if v == name)
        )
        members = {}
        for model, verified in registry.models.items():
            if len(verified.routes) != 1 or not required <= verified.capabilities:
                continue
            route = next(iter(verified.routes))
            if len(models[route]) == 1:
                members[route] = model
        if not members:
            print(name, "no eligible models")
            continue
        profile = profiles.get(name)
        if profile is None:
            profile = (
                client.post("profiles", json={"name": name, "empty": True})
                .raise_for_status()
                .json()
            )
            entries = [
                {"modelDbId": models[r][0], "priority": i, "enabled": True}
                for i, r in enumerate(members, 1)
            ]
            client.put(f"profiles/{profile['id']}/reorder", json=entries).raise_for_status()
        rows = client.get(f"profiles/{profile['id']}/models").raise_for_status().json()
        routes = [r["platform"] + "/" + r["model_id"] for r in rows if r["enabled"]]
        if profile["auto_include_new_models"] or not routes or not set(routes) <= members.keys():
            print(name, "membership mismatch, disabled locally")
            continue
        registry.profiles["auto:" + name] = [members[r] for r in routes]
        print(name, routes)


def main():
    registry = gateway.registry()
    token = os.getenv("FREELLMAPI_DASHBOARD_TOKEN") or dotenv_values(".env").get(
        "FREELLMAPI_DASHBOARD_TOKEN"
    )
    if not token:
        raise SystemExit("Set FREELLMAPI_DASHBOARD_TOKEN for setup only")
    path = settings.FREELLMAPI_REGISTRY
    registry.profiles.clear()
    path.write_text(registry.model_dump_json(indent=2))
    with httpx.Client(
        base_url=gateway.url().removesuffix("/v1") + "/api/",
        headers={"Authorization": "Bearer " + token},
        trust_env=False,
    ) as client:
        configure(client, registry)
    path.write_text(registry.model_dump_json(indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - never print dashboard responses
        raise SystemExit(f"Profile verification failed ({type(exc).__name__})") from None
