"""One embedding per item: text and photo embedded together (gemini-embedding-2)."""

import logging
from typing import Any

import httpx

from app import gemini
from app.storage import Storage

log = logging.getLogger(__name__)


def item_text(row: dict[str, Any]) -> str:
    a = row.get("attributes") or {}
    bits = [row["title"], row["description"], row.get("category"), a.get("color"), a.get("brand")]
    bits += a.get("distinguishing") or []
    return ". ".join(str(b) for b in bits if b)


def embed_row(row: dict[str, Any]) -> list[float] | None:
    """Embedding for a stored-shape item row, or None if Gemini failed (item is still saved)."""
    parts: list[dict[str, Any]] = [{"text": item_text(row)}]
    if row.get("image_b64"):
        parts.append({"inline_data": {"mime_type": row["image_mime"], "data": row["image_b64"]}})
    try:
        return gemini.embed(parts)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        log.warning("embedding failed: %s", type(exc).__name__)
        return None


def backfill(storage: Storage) -> int:
    """Embed rows that lack a vector (seed data, or reports saved while Gemini was down)."""
    done = 0
    for row in storage.list_unembedded():
        vector = embed_row(row)
        if vector is None:
            break  # Gemini is down; try again next start instead of hammering it
        storage.set_embedding(row["id"], vector)
        done += 1
    return done
