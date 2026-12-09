from datetime import UTC, datetime, timedelta

from app import gemini
from app.embeddings import backfill
from app.scoring import haversine_km
from app.search import top_matches
from tests.fake_storage import FakeStorage

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def item(kind, vec, days=0, lat=17.385, lng=78.486, id_=None):
    return {
        "id": id_ or f"{kind}-{vec}-{days}",
        "kind": kind,
        "embedding": vec,
        "lat": lat,
        "lng": lng,
        "event_time": (T0 + timedelta(days=days)).isoformat(),
    }


def test_cosine_ranks_opposite_kind_and_caps_at_five():
    query = item("lost", [1, 0])
    pool = [item("found", [1, 0.1 * i], id_=f"f{i}") for i in range(8)] + [item("lost", [1, 0], id_="same")]
    top = top_matches(query, pool)
    assert [m["id"] for m in top] == ["f0", "f1", "f2", "f3", "f4"]
    assert top[0]["similarity"] > top[-1]["similarity"] and "same" not in {m["id"] for m in top}


def test_time_and_distance_filters_drop_candidates():
    lost = item("lost", [1, 0], days=0)
    pool = [
        item("found", [1, 0], days=1, id_="ok"),
        item("found", [1, 0], days=-1, id_="found-before-lost"),
        item("found", [1, 0], days=30, id_="too-late"),
        item("found", [1, 0], days=1, lat=28.61, lng=77.20, id_="too-far"),
        item("found", [1, 0], days=1, lat=None, lng=None, id_="no-coords-kept"),
    ]
    assert {m["id"] for m in top_matches(lost, pool)} == {"ok", "no-coords-kept"}
    assert 1100 < haversine_km(17.385, 78.486, 28.61, 77.20) < 1300


def test_backfill_embeds_once_and_stops_when_gemini_is_down(monkeypatch):
    fake = FakeStorage()
    fake.insert_items(
        [
            {
                "kind": "lost",
                "title": "Wallet",
                "description": "black",
                "attributes": {},
                "is_sample": True,
                "image_b64": None,
            }
            for _ in range(3)
        ]
    )
    monkeypatch.setattr(gemini, "embed", lambda parts: [0.5] * gemini.EMBED_DIM)
    assert backfill(fake) == 3 and backfill(fake) == 0

    fake.insert_items(
        [
            {
                "kind": "found",
                "title": "Keys",
                "description": "x",
                "attributes": {},
                "is_sample": True,
                "image_b64": None,
            }
        ]
    )
    monkeypatch.setattr(gemini, "embed", lambda parts: (_ for _ in ()).throw(ValueError("down")))
    assert backfill(fake) == 0
