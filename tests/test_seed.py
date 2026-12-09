import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_storage
from app.seed import SEED_FILE, seed_if_empty
from tests.fake_storage import FakeStorage

PRIVATE_FIELDS = ["hidden_details", "contact_email", "manage_token_hash", "image_b64", "embedding"]
HIDDEN = [r["hidden_details"] for r in json.loads(SEED_FILE.read_text(encoding="utf-8"))]


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def make_client() -> tuple[TestClient, FakeStorage]:
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    return TestClient(app), fake


def test_seed_inserts_12_sample_rows_and_is_idempotent():
    _, fake = make_client()
    assert seed_if_empty(fake) == 12
    assert len(fake.rows) == 12 and all(r["is_sample"] for r in fake.rows)
    assert {r["kind"] for r in fake.rows} == {"lost", "found"}
    assert all(len(r["image_b64"]) * 3 // 4 < 20_000 for r in fake.rows)
    assert seed_if_empty(fake) == 0 and len(fake.rows) == 12


def test_hidden_details_never_in_list_or_detail_responses():
    client, fake = make_client()
    seed_if_empty(fake)
    bodies = [client.get("/api/items")]
    bodies += [client.get(f"/api/items/{r['id']}") for r in fake.rows]
    for r in bodies:
        assert r.status_code == 200
        for secret in HIDDEN + PRIVATE_FIELDS:
            assert secret not in r.text
    assert client.get(f"/api/items/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/items/not-a-uuid").status_code == 422
