import math
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app import gemini
from app.intake import new_token
from app.main import app, get_storage, matches_limit
from app.matching import PII_TITLE
from app.seed import build_rows
from tests.fake_storage import FakeStorage

SEED = {r["title"]: r for r in build_rows(datetime.now(UTC))}
CLUE = "R. KUMAR 21CS042"


@pytest.fixture
def setup(monkeypatch):
    """Owner's found wallet; lost candidates include a PII item (ID card) and items with owner clues."""
    fake = FakeStorage()
    token, token_hash = new_token()
    owner = {
        **SEED["Black wallet found near tables"],
        "embedding": [1.0, 0.0],
        "manage_token_hash": token_hash,
    }
    fake.insert_items([owner])
    for title, cos in (("Black leather wallet", 0.97), ("Student ID card (sample name)", 0.95)):
        row = {**SEED[title], "embedding": [cos, math.sqrt(1 - cos * cos)]}
        row["event_time"] = SEED["Black leather wallet"][
            "event_time"
        ]  # keep the ID card inside the time window
        row["attributes"] = {**row["attributes"], "owner_clues": [CLUE], "contains_pii": "ID card" in title}
        fake.insert_items([row])
    app.dependency_overrides[get_storage] = lambda: fake
    matches_limit.reset()
    monkeypatch.setattr(
        gemini, "generate_with_tools", lambda *a, **k: (_ for _ in ()).throw(ValueError("off"))
    )
    yield TestClient(app), fake, fake.rows[0]["id"], token
    app.dependency_overrides.clear()


def test_matches_need_the_owners_token(setup):
    client, _, item_id, token = setup
    url = f"/api/items/{item_id}/matches"
    assert client.get(url).status_code == 422
    assert client.get(url, headers={"X-Manage-Token": "x" * 43}).status_code == 404
    assert client.get(url, headers={"X-Manage-Token": token}).status_code == 200


def test_matches_response_leaks_nothing_private(setup):
    client, fake, item_id, token = setup
    res = client.get(f"/api/items/{item_id}/matches", headers={"X-Manage-Token": token})
    body = res.json()
    secrets = [CLUE, "owner_clues", "hidden_details", "contact_email", "sample@example.invalid", "image_b64",
               "manage_token_hash", "\"embedding\":[", token]  # fmt: skip
    secrets += [r["hidden_details"] for r in fake.rows] + [r["image_b64"][:40] for r in fake.rows]
    for s in secrets:
        assert s not in res.text
    pii = [c for c in body["candidates"] if c["pii_withheld"]]
    assert pii and pii[0]["title"] == PII_TITLE and pii[0]["attributes"] == {} and pii[0]["reasons"] == []
    assert "Student ID" not in res.text and "blue lanyard" not in res.text
