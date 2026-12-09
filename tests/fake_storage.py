"""In-memory stand-in for Storage (same methods) so tests never touch Supabase."""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.storage import PUBLIC_COLUMNS

PUBLIC = PUBLIC_COLUMNS.split(",")


class FakeStorage:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def has_samples(self) -> bool:
        return any(r["is_sample"] for r in self.rows)

    def insert_items(self, rows: list[dict[str, Any]]) -> None:
        now = datetime.now(UTC).isoformat()
        for r in rows:
            self.rows.append({**r, "id": str(uuid.uuid4()), "status": "reported", "created_at": now})

    def insert_item(self, row: dict[str, Any]) -> str:
        self.insert_items([row])
        return self.rows[-1]["id"]

    def list_items(self) -> list[dict[str, Any]]:
        return [{k: r.get(k) for k in PUBLIC} for r in self.rows]

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        return next((i for i in self.list_items() if i["id"] == item_id), None)
