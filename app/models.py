from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.rerank import Difference
from app.sanitize import clean_text


class PublicItem(BaseModel):
    """Everything a stranger may see. Used as response_model so no other column can leak."""

    id: UUID
    kind: Literal["lost", "found"]
    status: str
    title: str
    description: str
    category: str | None = None
    attributes: dict[str, Any]
    location_text: str | None = None
    lat: float | None = None
    lng: float | None = None
    event_time: datetime
    is_sample: bool
    created_at: datetime

    @field_validator("attributes", mode="after")
    @classmethod
    def _hide_owner_clues(cls, v: dict[str, Any]) -> dict[str, Any]:
        """owner_clues could let a stranger fish for ownership, so they stay server-side."""
        return {k: x for k, x in v.items() if k != "owner_clues"}


_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ItemCreate(BaseModel):
    """Validated intake form. Everything the reporter may send; nothing else is accepted."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["lost", "found"]
    description: str = Field(min_length=10, max_length=1000)
    location_text: str = Field(min_length=2, max_length=120)
    event_time: datetime
    hidden_details: str | None = Field(default=None, max_length=500)
    contact_email: str | None = Field(default=None, max_length=254, pattern=_EMAIL)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("hidden_details", "contact_email", "lat", "lng", mode="before")
    @classmethod
    def _blank_is_none(cls, v: object) -> object:
        return None if v == "" else v

    @field_validator("description", "location_text", "hidden_details", mode="after")
    @classmethod
    def _clean(cls, v: str | None) -> str | None:
        return None if v is None else clean_text(v, 1000)

    @field_validator("event_time", mode="after")
    @classmethod
    def _plausible_time(cls, v: datetime) -> datetime:
        v = v if v.tzinfo else v.replace(tzinfo=UTC)
        now = datetime.now(UTC)
        if v > now + timedelta(minutes=5) or v < now - timedelta(days=365):
            raise ValueError("event_time must be within the last year and not in the future")
        return v


class ItemCreated(BaseModel):
    """Response to a new report. The token is shown once; only its hash is stored."""

    id: UUID
    manage_token: str
    extraction: Literal["done", "pending"]


class ScoreBreakdown(BaseModel):
    embedding: float
    location: float
    time: float
    category: float
    deterministic: int
    rerank: int | None
    final: int
    contradictions: list[str]


class MatchCandidate(BaseModel):
    """A candidate as the owner sees it: public fields only, PII items reduced to a placeholder."""

    id: UUID
    title: str
    category: str | None = None
    attributes: dict[str, Any]
    location_text: str | None = None
    event_time: datetime
    score: int
    status: Literal["matched", "possible"]
    breakdown: ScoreBreakdown
    reasons: list[str]
    distinguishing_differences: list[Difference]
    pii_withheld: bool


class MatchesResponse(BaseModel):
    item_id: UUID
    decision: Literal["abstain", "twin_alert", "high", "medium"]
    band: Literal["high", "medium", "low"]
    top: int | None
    margin: int | None
    question: str | None
    note: str | None
    reranked: bool
    candidates: list[MatchCandidate]
