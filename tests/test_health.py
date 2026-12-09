from fastapi.testclient import TestClient

from app.main import app
from app.storage import Storage

client = TestClient(app)


def test_healthz_ok():
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_index_served_with_lang_and_skip_link():
    r = client.get("/")
    assert r.status_code == 200
    assert '<html lang="en">' in r.text and 'class="skip"' in r.text


def test_storage_roundtrip(tmp_path):
    s = Storage(tmp_path)
    s.save_item("a", "lost", {"id": "a"})
    assert s.get_item("a") == {"id": "a"}
    assert s.list_items("lost") == [{"id": "a"}] and s.list_items("found") == []
    assert s.get_item("missing") is None
