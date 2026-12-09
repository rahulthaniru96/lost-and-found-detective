"""Candidate search: opposite kind, time window, distance cap, then numpy cosine, top K."""

from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from typing import Any

import numpy as np

TOP_K = 5
MAX_GAP_DAYS = 14
MAX_DISTANCE_KM = 25.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(a))


def _when(value: datetime | str) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


def _plausible(item: dict[str, Any], other: dict[str, Any]) -> bool:
    """Found must not precede lost, and within MAX_GAP_DAYS; distance checked when both have coords."""
    lost, found = (item, other) if item["kind"] == "lost" else (other, item)
    gap_days = (_when(found["event_time"]) - _when(lost["event_time"])).total_seconds() / 86400
    if not 0 <= gap_days <= MAX_GAP_DAYS:
        return False
    coords = (item.get("lat"), item.get("lng"), other.get("lat"), other.get("lng"))
    return None in coords or haversine_km(*coords) <= MAX_DISTANCE_KM


def top_matches(
    item: dict[str, Any], candidates: list[dict[str, Any]], k: int = TOP_K
) -> list[dict[str, Any]]:
    """Return up to k `{id, similarity}` ranked by cosine similarity. `item` needs an embedding."""
    pool = [c for c in candidates if c["kind"] != item["kind"] and c.get("embedding") and _plausible(item, c)]
    if not pool:
        return []
    matrix = np.array([c["embedding"] for c in pool], dtype=np.float64)
    query = np.array(item["embedding"], dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    sims = np.divide(matrix @ query, norms, out=np.zeros(len(pool)), where=norms > 0)
    order = np.argsort(-sims)[:k]
    return [{"id": pool[i]["id"], "similarity": float(sims[i])} for i in order]
