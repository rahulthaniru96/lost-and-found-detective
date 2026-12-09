"""All configuration comes from environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: Path
    gemini_api_key: str
    gemini_model: str
    embed_model: str


def get_settings() -> Settings:
    return Settings(
        port=int(os.environ.get("PORT", "8080")),
        data_dir=Path(os.environ.get("DATA_DIR", "./data")),
        gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
        gemini_model=os.environ.get("GEMINI_MODEL", ""),  # verified in Task 3
        embed_model=os.environ.get("EMBED_MODEL", ""),  # verified in Task 4
    )
