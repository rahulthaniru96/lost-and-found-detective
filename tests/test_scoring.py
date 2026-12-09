from datetime import UTC, datetime, timedelta

import pytest

from app import scoring
from app.scoring import category_score, embedding_score, location_score, score, time_score, veto

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def row(kind, hours=0, lat=12.9709, lng=77.5953, category="wallet"):
    return {
        "kind": kind,
        "event_time": (T0 + timedelta(hours=hours)).isoformat(),
        "lat": lat,
        "lng": lng,
        "category": category,
    }


@pytest.mark.parametrize(
    ("sim", "photos", "expected"),
    [(0.90, True, 1.0), (0.725, True, 0.5), (0.55, True, 0.0), (0.80, False, 1.0), (0.2, False, 0.0)],
)
def test_embedding_score_is_linear_per_modality_and_clamped(sim, photos, expected):
    assert embedding_score(sim, photos) == pytest.approx(expected)


def test_text_only_report_against_photo_item_keeps_embedding_credit():
    """Regression: real red-tag keys case, text-only report vs photo seed item at cosine 0.634 scored 0."""
    lost, found = row("lost"), {**row("found", hours=2), "image_mime": "image/jpeg"}
    b = score(lost, found, similarity=0.634)
    assert b.embedding == pytest.approx((0.634 - 0.45) / 0.35, abs=1e-3) and b.embedding > 0.5


def test_location_time_and_category_components():
    lost = row("lost")
    assert location_score(lost, row("found")) == 1.0
    assert location_score(lost, row("found", lat=12.9799)) == pytest.approx(0.5, abs=0.01)  # ~1 km
    assert location_score(lost, row("found", lat=None)) == scoring.NEUTRAL
    assert time_score(lost, row("found", hours=0)) == 1.0
    assert time_score(lost, row("found", hours=7 * 24)) == pytest.approx(0.5)
    assert (category_score("Keys", " keys"), category_score("keys", "wallet"), category_score(None, "x")) == (
        1.0,
        0.0,
        scoring.NEUTRAL,
    )


def test_score_weights_sum_to_100_points_for_a_perfect_pair():
    b = score(row("lost"), row("found"), similarity=1.0)  # no photos: text range, 1.0 clamps
    assert sum(scoring.WEIGHTS.values()) == pytest.approx(1.0)
    assert (b.embedding, b.location, b.time, b.category, b.deterministic) == (1.0, 1.0, 1.0, 1.0, 100)


@pytest.mark.parametrize(
    ("other", "reason"),
    [
        (row("lost", hours=1), "same_kind"),
        (row("found", hours=-1), "found_before_lost"),
        (row("found", hours=15 * 24), "outside_time_window"),
        (row("found", hours=1, lat=28.61, lng=77.20), "beyond_distance_cap"),
        (row("found", hours=1, lat=None), None),
    ],
)
def test_each_hard_veto(other, reason):
    assert veto(row("lost"), other) == reason
