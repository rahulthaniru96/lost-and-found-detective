from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz_ok():
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_index_served_with_lang_and_skip_link():
    r = client.get("/")
    assert r.status_code == 200
    assert '<html lang="en">' in r.text and 'class="skip"' in r.text
    assert "SAMPLE are fake demo data" in r.text and "not a real recovery service" in r.text
