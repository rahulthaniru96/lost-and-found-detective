"""All configuration comes from environment variables (.env for local dev only)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    embed_model: str
    supabase_url: str
    supabase_service_key: str
    retention_days: int


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
        gemini_model=os.environ.get("GEMINI_MODEL", ""),
        embed_model=os.environ.get("EMBED_MODEL", ""),
        supabase_url=os.environ.get("SUPABASE_URL", ""),
        supabase_service_key=os.environ.get("SUPABASE_SERVICE_KEY", ""),
        retention_days=int(os.environ.get("RETENTION_DAYS", "30")),
    )
