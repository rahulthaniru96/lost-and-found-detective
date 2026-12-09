"""Deterministic match score: pure functions, no network. Code decides every number."""

from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from typing import Any

from pydantic import BaseModel

WEIGHTS = {"embedding": 0.50, "location": 0.20, "time": 0.15, "category": 0.15}
# Cosine -> 0..1, linear between (low, high), clamped. Text-vs-photo embeddings sit lower than photo-vs-photo.
# shortcut: starting guesses tuned by eye on the 12 seed items; retune on a labelled set
PHOTO_RANGE = (0.55, 0.90)  # both items have a photo
TEXT_RANGE = (0.45, 0.80)  # at least one side has no photo (neither-photo pairs untested)
LOCATION_SCALE_KM = 2.0  # campus scale: 0 km scores 1.0, 2 km or more scores 0
MAX_GAP_DAYS = 14
MAX_DISTANCE_KM = 25.0
NEUTRAL = 0.5  # used when a field is missing, so absence neither helps nor hurts much


class Breakdown(BaseModel):
    embedding: float
    location: float
    time: float
    category: float
    deterministic: int  # 0-100 points


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(a))


def _when(value: datetime | str) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


def _gap_days(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Days from the lost event to the found event (negative if found before lost)."""
    lost, found = (a, b) if a["kind"] == "lost" else (b, a)
    return (_when(found["event_time"]) - _when(lost["event_time"])).total_seconds() / 86400


def _distance_km(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    coords = (a.get("lat"), a.get("lng"), b.get("lat"), b.get("lng"))
    return None if None in coords else haversine_km(*coords)


def veto(a: dict[str, Any], b: dict[str, Any]) -> str | None:
    """Hard rule that removes a candidate outright, or None if the pair is possible."""
    if a["kind"] == b["kind"]:
        return "same_kind"
    gap = _gap_days(a, b)
    if gap < 0:
        return "found_before_lost"
    if gap > MAX_GAP_DAYS:
        return "outside_time_window"
    distance = _distance_km(a, b)
    if distance is not None and distance > MAX_DISTANCE_KM:
        return "beyond_distance_cap"
    return None


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def embedding_score(similarity: float, both_photos: bool) -> float:
    low, high = PHOTO_RANGE if both_photos else TEXT_RANGE
    return _clip((similarity - low) / (high - low))


def _has_photo(row: dict[str, Any]) -> bool:
    return bool(row.get("image_mime"))


def location_score(a: dict[str, Any], b: dict[str, Any]) -> float:
    distance = _distance_km(a, b)
    return NEUTRAL if distance is None else _clip(1 - distance / LOCATION_SCALE_KM)


def time_score(a: dict[str, Any], b: dict[str, Any]) -> float:
    return _clip(1 - _gap_days(a, b) / MAX_GAP_DAYS)


def category_score(a: str | None, b: str | None) -> float:
    if not a or not b:
        return NEUTRAL
    return 1.0 if a.strip().casefold() == b.strip().casefold() else 0.0


def score(a: dict[str, Any], b: dict[str, Any], similarity: float) -> Breakdown:
    parts = {
        "embedding": embedding_score(similarity, _has_photo(a) and _has_photo(b)),
        "location": location_score(a, b),
        "time": time_score(a, b),
        "category": category_score(a.get("category"), b.get("category")),
    }
    total = sum(WEIGHTS[k] * v for k, v in parts.items())
    return Breakdown(**{k: round(v, 3) for k, v in parts.items()}, deterministic=round(100 * total))
