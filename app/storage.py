"""SQLite-backed storage behind a small interface so the store can be swapped."""
import json
import sqlite3
from pathlib import Path
from typing import Any


class Storage:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / "images").mkdir(exist_ok=True)
        self._db = sqlite3.connect(data_dir / "lostfound.db", check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS items ("
            "id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL)"
        )
        self._db.commit()

    def save_item(self, item_id: str, kind: str, data: dict[str, Any]) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO items (id, kind, data) VALUES (?, ?, ?)",
            (item_id, kind, json.dumps(data)),
        )
        self._db.commit()

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        row = self._db.execute("SELECT data FROM items WHERE id = ?", (item_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def list_items(self, kind: str) -> list[dict[str, Any]]:
        rows = self._db.execute("SELECT data FROM items WHERE kind = ?", (kind,)).fetchall()
        return [json.loads(r[0]) for r in rows]
