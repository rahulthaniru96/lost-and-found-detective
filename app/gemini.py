"""Shared Gemini REST client (one reused httpx client; key sent in a header, never in the URL)."""

from typing import Any

import httpx

from app.config import get_settings

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT_S = 30.0

_client = httpx.Client(base_url=BASE_URL, timeout=TIMEOUT_S)


def generate_json(parts: list[dict[str, Any]], schema: dict[str, Any], system: str) -> str:
    """Call generateContent in JSON mode and return the raw text. Raises on any failure."""
    s = get_settings()
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": schema,
            "temperature": 0,
            "maxOutputTokens": 1024,
            "thinkingConfig": {"thinkingLevel": "low"},
        },
    }
    res = _client.post(
        f"/models/{s.gemini_model}:generateContent",
        headers={"x-goog-api-key": s.gemini_api_key},
        json=body,
    )
    res.raise_for_status()
    return res.json()["candidates"][0]["content"]["parts"][0]["text"]


EMBED_DIM = 768


def embed(parts: list[dict[str, Any]]) -> list[float]:
    """Return one embedding for text and/or image parts. Raises on any failure."""
    s = get_settings()
    res = _client.post(
        f"/models/{s.embed_model}:embedContent",
        headers={"x-goog-api-key": s.gemini_api_key},
        json={"content": {"parts": parts}, "outputDimensionality": EMBED_DIM},
    )
    res.raise_for_status()
    values = res.json()["embedding"]["values"]
    if len(values) != EMBED_DIM:
        raise ValueError("unexpected embedding size")
    return [float(v) for v in values]
