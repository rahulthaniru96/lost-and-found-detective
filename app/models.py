from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel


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
