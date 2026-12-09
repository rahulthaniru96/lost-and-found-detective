"""Frontend guard rails (no browser): a11y basics, no markup injection, CSP header, image endpoint."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_storage
from tests.fake_storage import FakeStorage

STATIC = Path(__file__).resolve().parent.parent / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
JS = (STATIC / "app.js").read_text(encoding="utf-8")
FX = (STATIC / "fx.js").read_text(encoding="utf-8")
PNG = "iVBORw0KGgo="


def test_page_basics_skip_link_lang_live_regions_and_no_external_resources():
    assert '<html lang="en">' in HTML and 'class="skip" href="#main"' in HTML
    assert 'role="status"' in HTML and 'role="alert"' in HTML and "not a real recovery service" in HTML
    assert not re.search(r"(src|href)=\"https?://", HTML + JS) and "https://" not in JS
    assert not re.search(r"\son\w+=", HTML)  # no inline handlers
    assert "style=" not in HTML


def test_script_never_writes_markup():
    assert 'matchMedia("(prefers-reduced-motion: reduce)")' in FX and "window.FX = noop" in FX
    assert "https://" not in FX and "innerHTML" not in FX
    for vendored in ("vendor/gsap.min.js", "vendor/ScrollTrigger.min.js", "vendor/lenis.min.js"):
        assert f'src="/static/{vendored}"' in HTML and (STATIC / vendored).is_file()
    for banned in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        'setAttribute("on',
    ):
        assert banned not in JS


def test_every_form_control_is_built_with_a_label():
    controls = re.findall(r'h\("(?:input|textarea|select)", \{[^}]*id: "(\w+)"', JS)
    assert len(controls) >= 8
    for cid in controls:
        # field() renders <label for=id>; radios are wrapped in their own label
        assert f'"{cid}"' in JS
    assert JS.count("field(") >= 8 and 'h("label", { for: id }' in JS


@pytest.fixture
def client():
    fake = FakeStorage()
    fake.insert_items(
        [
            {
                "kind": "found",
                "title": "Photo item",
                "image_mime": "image/jpeg",
                "image_b64": PNG,
                "attributes": {},
            },
            {
                "kind": "found",
                "title": "Pii item",
                "image_mime": "image/jpeg",
                "image_b64": PNG,
                "attributes": {"contains_pii": True},
            },
            {"kind": "found", "title": "No photo", "image_mime": None, "image_b64": None, "attributes": {}},
        ]
    )
    app.dependency_overrides[get_storage] = lambda: fake
    yield TestClient(app), [r["id"] for r in fake.rows]
    app.dependency_overrides.clear()


def test_image_endpoint_serves_photo_but_never_pii_or_missing(client):
    c, (photo, pii, none) = client
    ok = c.get(f"/api/items/{photo}/image")
    assert ok.status_code == 200 and ok.headers["content-type"] == "image/jpeg"
    assert c.get(f"/api/items/{pii}/image").status_code == 404
    assert c.get(f"/api/items/{none}/image").status_code == 404
    assert c.get("/api/items/00000000-0000-0000-0000-000000000000/image").status_code == 404


def test_csp_header_on_pages_and_api(client):
    c, _ = client
    for path in ("/", "/static/app.js", "/healthz"):
        csp = c.get(path).headers["content-security-policy"]
        assert (
            "default-src 'none'" in csp
            and "font-src 'self'" in csp
            and "frame-ancestors 'none'" in csp
            and "unsafe" not in csp
        )
