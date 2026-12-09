"""Intake helpers: image validation (by content), EXIF strip, resize, token and row building."""

import base64
import hashlib
import hmac
import io
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from app.extract import Extraction
from app.models import ItemCreate

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_SIDE_PX = 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 25_000_000  # decompression-bomb guard


class ImageError(ValueError):
    """Upload is not an acceptable image. Message is safe to show the client."""


def process_image(data: bytes) -> bytes:
    """Verify real type by content, drop all metadata (EXIF/GPS), resize, return JPEG bytes."""
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageError("Image must be 2 MB or smaller")
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.format not in ALLOWED_FORMATS:
                raise ImageError("Only JPEG, PNG or WebP images are accepted")
            img.load()
            upright = ImageOps.exif_transpose(img)
            rgba = upright.convert("RGBA")
            clean = Image.new("RGB", rgba.size, "white")
            clean.paste(rgba, mask=rgba.getchannel("A"))
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ImageError("File is not a valid image") from exc
    clean.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
    out = io.BytesIO()
    clean.save(out, format="JPEG", quality=85)  # fresh image: no EXIF carried over
    return out.getvalue()


def new_token() -> tuple[str, str]:
    """Return (token to show once, SHA-256 hex to store)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), stored_hash)


def build_row(
    form: ItemCreate,
    extraction: Extraction | None,
    image_jpeg: bytes | None,
    token_hash: str,
    retention_days: int,
) -> dict[str, Any]:
    attrs: dict[str, Any] = {"extraction": "pending"}
    title = form.description[:60]
    category = None
    if extraction:
        title, category = extraction.title or title, extraction.category
        attrs = {
            "extraction": "done",
            "color": extraction.color,
            "brand": extraction.brand,
            "distinguishing": extraction.distinguishing,
            "owner_clues": extraction.owner_clues,
            "contains_pii": extraction.contains_pii,
        }
    return {
        "kind": form.kind,
        "title": title,
        "description": form.description,
        "category": category,
        "attributes": attrs,
        "hidden_details": form.hidden_details,
        "location_text": form.location_text,
        "lat": form.lat,
        "lng": form.lng,
        "event_time": form.event_time.isoformat(),
        "contact_email": form.contact_email,
        "image_mime": "image/jpeg" if image_jpeg else None,
        "image_b64": base64.b64encode(image_jpeg).decode() if image_jpeg else None,
        "manage_token_hash": token_hash,
        "is_sample": False,
        "expires_at": (datetime.now(UTC) + timedelta(days=retention_days)).isoformat(),
    }
