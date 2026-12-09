"""In-memory stand-in for Storage (same methods) so tests never touch Supabase."""

import threading
import uuid
from datetime import UTC, datetime
from typing import Any

from app.storage import PUBLIC_COLUMNS

PUBLIC = PUBLIC_COLUMNS.split(",")


def _live(row: dict[str, Any]) -> bool:
    return row.get("expires_at") is None or row["expires_at"] > datetime.now(UTC).isoformat()


class FakeStorage:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.matches: list[dict[str, Any]] = []
        self.attempts: list[dict[str, Any]] = []
        self.notifications: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def has_samples(self) -> bool:
        return any(r["is_sample"] for r in self.rows)

    def insert_items(self, rows: list[dict[str, Any]]) -> None:
        now = datetime.now(UTC).isoformat()
        for r in rows:
            self.rows.append({**r, "id": str(uuid.uuid4()), "status": "reported", "created_at": now})

    def insert_item(self, row: dict[str, Any]) -> str:
        self.insert_items([row])
        return self.rows[-1]["id"]

    def set_embedding(self, item_id: str, vector: list[float]) -> None:
        next(r for r in self.rows if r["id"] == item_id)["embedding"] = vector

    def list_unembedded(self, limit: int = 50) -> list[dict[str, Any]]:
        return [r for r in self.rows if _live(r) and not r.get("embedding")][:limit]

    def list_candidates(self, kind: str) -> list[dict[str, Any]]:
        return [r for r in self.rows if _live(r) and r["kind"] == kind and r.get("embedding")]

    def get_owner_item(self, item_id: str) -> dict[str, Any] | None:
        return next((r for r in self.rows if _live(r) and r["id"] == item_id), None)

    def list_items(self) -> list[dict[str, Any]]:
        return [{k: r.get(k) for k in PUBLIC} for r in self.rows if _live(r)]

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        return next((i for i in self.list_items() if i["id"] == item_id), None)

    def get_image(self, item_id: str) -> dict[str, Any] | None:
        row = self.get_owner_item(item_id)
        return row and {k: row.get(k) for k in ("image_mime", "image_b64", "attributes")}

    def get_party(self, item_id: str) -> dict[str, Any] | None:
        return self.get_owner_item(item_id)

    def delete_item(self, item_id: str) -> None:
        self.rows = [r for r in self.rows if r["id"] != item_id]
        gone = {m["id"] for m in self.matches if item_id in (m["lost_item_id"], m["found_item_id"])}
        self.matches = [m for m in self.matches if m["id"] not in gone]
        self.attempts = [a for a in self.attempts if a["match_id"] not in gone]
        self.notifications = [n for n in self.notifications if n["item_id"] != item_id]

    def delete_expired(self) -> None:
        for r in [r for r in self.rows if not _live(r)]:
            self.delete_item(r["id"])

    def set_item_status(self, item_id: str, status: str) -> None:
        next(r for r in self.rows if r["id"] == item_id)["status"] = status

    def list_item_matches(self, item_id: str) -> list[dict[str, Any]]:
        return [dict(m) for m in self.matches if item_id in (m["lost_item_id"], m["found_item_id"])]

    def upsert_match(self, row: dict[str, Any]) -> dict[str, Any]:
        key = (row["lost_item_id"], row["found_item_id"])
        old = next((m for m in self.matches if (m["lost_item_id"], m["found_item_id"]) == key), None)
        if old is None:
            old = {"id": str(uuid.uuid4())}
            self.matches.append(old)
        old.update(row)
        return {k: old[k] for k in ("id", "lost_item_id", "found_item_id", "score", "state")}

    def get_match(self, match_id: str) -> dict[str, Any] | None:
        return next((dict(m) for m in self.matches if m["id"] == match_id), None)

    def set_match_state(self, match_id: str, state: str) -> None:
        next(m for m in self.matches if m["id"] == match_id)["state"] = state

    def list_attempts(self, match_id: str) -> list[dict[str, Any]]:
        rows = [dict(a) for a in self.attempts if a["match_id"] == match_id]
        return sorted(rows, key=lambda a: a["attempt_no"])

    def insert_attempt(self, row: dict[str, Any]) -> str | None:
        if any(
            a["match_id"] == row["match_id"] and a["attempt_no"] == row["attempt_no"] for a in self.attempts
        ):
            return None  # mirrors the unique index
        self.attempts.append({"answers": None, "passed": None, **row, "id": str(uuid.uuid4())})
        return self.attempts[-1]["id"]

    def claim_attempt(self, row: dict[str, Any], pending_id: str | None) -> str | None:
        with self.lock:  # the real DB makes this atomic with a conditional UPDATE / unique index
            if pending_id:
                held = next(a for a in self.attempts if a["id"] == pending_id)
                if held["answers"] is not None:
                    return None
                held["answers"] = row["answers"]
                return pending_id
            return self.insert_attempt(row)

    def update_attempt(self, attempt_id: str, fields: dict[str, Any]) -> None:
        next(a for a in self.attempts if a["id"] == attempt_id).update(fields)

    def add_notification(self, item_id: str, message: str) -> None:
        now = datetime.now(UTC).isoformat()
        self.notifications.append({"item_id": item_id, "message": message, "read": False, "created_at": now})

    def list_notifications(self, item_id: str) -> list[dict[str, Any]]:
        return [
            {k: n[k] for k in ("message", "read", "created_at")}
            for n in reversed(self.notifications)
            if n["item_id"] == item_id
        ]
