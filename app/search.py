"""Candidate search: hard vetoes first, then numpy cosine similarity, top K."""

from typing import Any

import numpy as np

from app.scoring import veto

TOP_K = 5


def top_matches(
    item: dict[str, Any], candidates: list[dict[str, Any]], k: int = TOP_K
) -> list[dict[str, Any]]:
    """Return up to k `{id, similarity}` ranked by cosine similarity. `item` needs an embedding."""
    pool = [c for c in candidates if c.get("embedding") and veto(item, c) is None]
    if not pool:
        return []
    matrix = np.array([c["embedding"] for c in pool], dtype=np.float64)
    query = np.array(item["embedding"], dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    sims = np.divide(matrix @ query, norms, out=np.zeros(len(pool)), where=norms > 0)
    order = np.argsort(-sims)[:k]
    return [{"id": pool[i]["id"], "similarity": float(sims[i])} for i in order]
