"""Sample data loader: runs at startup, only when no sample rows exist (idempotent)."""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.storage import Storage

SEED_FILE = Path(__file__).resolve().parent.parent / "seed" / "items.json"
SAMPLE_CONTACT = "sample@example.invalid"


def build_rows(now: datetime) -> list[dict[str, Any]]:
    rows = []
    for raw in json.loads(SEED_FILE.read_text(encoding="utf-8")):
        row = {k: v for k, v in raw.items() if k != "hours_ago"}
        row["event_time"] = (now - timedelta(hours=raw["hours_ago"])).isoformat()
        row["is_sample"] = True
        row["contact_email"] = SAMPLE_CONTACT
        # nobody holds the token: sample rows cannot be managed or deleted via the API
        row["manage_token_hash"] = hashlib.sha256(secrets.token_bytes(16)).hexdigest()
        rows.append(row)
    return rows


def seed_if_empty(storage: Storage) -> int:
    if storage.has_samples():
        return 0
    rows = build_rows(datetime.now(timezone.utc))
    storage.insert_items(rows)
    return len(rows)
