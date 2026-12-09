"""The only module that talks to Supabase. Touches `lf_*` tables only (the project is shared)."""

from datetime import UTC, datetime
from typing import Any

from postgrest.exceptions import APIError
from supabase import Client, create_client

from app.config import get_settings

PUBLIC_COLUMNS = (
    "id,kind,status,title,description,category,attributes,location_text,"
    "lat,lng,event_time,is_sample,created_at"
)

EMBED_SOURCE_COLUMNS = "id,title,description,category,attributes,image_mime,image_b64"
CANDIDATE_COLUMNS = (
    "id,kind,status,title,description,category,attributes,location_text,"
    "event_time,lat,lng,embedding,image_mime"
)
OWNER_COLUMNS = CANDIDATE_COLUMNS + ",manage_token_hash"
# server-side only: for token checks, verification and handoff. Never returned to a client as is.
PARTY_COLUMNS = (
    "id,kind,status,title,description,category,attributes,location_text,hidden_details,contact_email,"
    "manage_token_hash"
)
MATCH_COLUMNS = "id,lost_item_id,found_item_id,score,state"


def _now() -> str:
    return datetime.now(UTC).isoformat()


class Storage:
    def __init__(self, client: Client) -> None:
        self._db = client

    @classmethod
    def from_env(cls) -> "Storage":
        s = get_settings()
        return cls(create_client(s.supabase_url, s.supabase_service_key))

    def has_samples(self) -> bool:
        res = self._db.table("lf_items").select("id").eq("is_sample", True).limit(1).execute()
        return bool(res.data)

    def insert_items(self, rows: list[dict[str, Any]]) -> None:
        self._db.table("lf_items").insert(rows).execute()

    def insert_item(self, row: dict[str, Any]) -> str:
        res = self._db.table("lf_items").insert(row).execute()
        return res.data[0]["id"]

    def set_embedding(self, item_id: str, vector: list[float]) -> None:
        self._db.table("lf_items").update({"embedding": vector}).eq("id", item_id).execute()

    def list_unembedded(self, limit: int = 50) -> list[dict[str, Any]]:
        res = (
            self._db.table("lf_items")
            .select(EMBED_SOURCE_COLUMNS)
            .is_("embedding", "null")
            .gt("expires_at", _now())
            .limit(limit)
            .execute()
        )
        return res.data

    def list_candidates(self, kind: str) -> list[dict[str, Any]]:
        res = (
            self._db.table("lf_items")
            .select(CANDIDATE_COLUMNS)
            .eq("kind", kind)
            .gt("expires_at", _now())
            .not_.is_("embedding", "null")
            .limit(200)
            .execute()
        )
        return res.data

    def get_owner_item(self, item_id: str) -> dict[str, Any] | None:
        """Private row for token-checked owner views. Never return it to a client as is."""
        res = (
            self._db.table("lf_items")
            .select(OWNER_COLUMNS)
            .eq("id", item_id)
            .gt("expires_at", _now())
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def list_items(self) -> list[dict[str, Any]]:
        res = (
            self._db.table("lf_items")
            .select(PUBLIC_COLUMNS)
            .gt("expires_at", _now())
            .order("event_time", desc=True)
            .limit(200)
            .execute()
        )
        return res.data

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        res = (
            self._db.table("lf_items")
            .select(PUBLIC_COLUMNS)
            .eq("id", item_id)
            .gt("expires_at", _now())
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def get_image(self, item_id: str) -> dict[str, Any] | None:
        res = (
            self._db.table("lf_items")
            .select("image_mime,image_b64,attributes")
            .eq("id", item_id)
            .gt("expires_at", _now())
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def get_party(self, item_id: str) -> dict[str, Any] | None:
        res = (
            self._db.table("lf_items")
            .select(PARTY_COLUMNS)
            .eq("id", item_id)
            .gt("expires_at", _now())
            .limit(1)
            .execute()
        )
        return res.data[0] if res.data else None

    def delete_item(self, item_id: str) -> None:
        """Matches, attempts and notifications go with it (ON DELETE CASCADE)."""
        self._db.table("lf_items").delete().eq("id", item_id).execute()

    def delete_expired(self) -> None:
        self._db.table("lf_items").delete().lte("expires_at", _now()).execute()

    def set_item_status(self, item_id: str, status: str) -> None:
        self._db.table("lf_items").update({"status": status}).eq("id", item_id).execute()

    def list_item_matches(self, item_id: str) -> list[dict[str, Any]]:
        """Every stored match where the item is either side. `item_id` is a validated UUID."""
        res = (
            self._db.table("lf_matches")
            .select(MATCH_COLUMNS)
            .or_(f"lost_item_id.eq.{item_id},found_item_id.eq.{item_id}")
            .execute()
        )
        return res.data

    def upsert_match(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self._db.table("lf_matches").upsert(row, on_conflict="lost_item_id,found_item_id").execute()
        return {k: res.data[0][k] for k in MATCH_COLUMNS.split(",")}

    def get_match(self, match_id: str) -> dict[str, Any] | None:
        res = self._db.table("lf_matches").select(MATCH_COLUMNS).eq("id", match_id).limit(1).execute()
        return res.data[0] if res.data else None

    def set_match_state(self, match_id: str, state: str) -> None:
        self._db.table("lf_matches").update({"state": state}).eq("id", match_id).execute()

    def list_attempts(self, match_id: str) -> list[dict[str, Any]]:
        """Oldest first. Rows hold questions WITH expected answers: server-side only."""
        res = (
            self._db.table("lf_verification_attempts")
            .select("id,questions,answers,passed,attempt_no")
            .eq("match_id", match_id)
            .order("attempt_no")
            .execute()
        )
        return res.data

    def insert_attempt(self, row: dict[str, Any]) -> str | None:
        """None if that (match_id, attempt_no) slot already exists (unique index)."""
        try:
            return self._db.table("lf_verification_attempts").insert(row).execute().data[0]["id"]
        except APIError as exc:
            if exc.code == "23505":  # unique_violation
                return None
            raise

    def claim_attempt(self, row: dict[str, Any], pending_id: str | None) -> str | None:
        """Atomically take the next attempt slot; None if a concurrent request got it first.

        An unfilled row is claimed by a conditional update (answers IS NULL); a new row relies on the unique
        index on (match_id, attempt_no). `row["answers"]` is the non-null claim marker.
        """
        table = self._db.table("lf_verification_attempts")
        if pending_id:
            res = (
                table.update({"answers": row["answers"]})
                .eq("id", pending_id)
                .is_("answers", "null")
                .execute()
            )
            return pending_id if res.data else None
        return self.insert_attempt(row)

    def update_attempt(self, attempt_id: str, fields: dict[str, Any]) -> None:
        self._db.table("lf_verification_attempts").update(fields).eq("id", attempt_id).execute()

    def add_notification(self, item_id: str, message: str) -> None:
        self._db.table("lf_notifications").insert({"item_id": item_id, "message": message}).execute()

    def list_notifications(self, item_id: str) -> list[dict[str, Any]]:
        res = (
            self._db.table("lf_notifications")
            .select("message,read,created_at")
            .eq("item_id", item_id)
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )
        return res.data
