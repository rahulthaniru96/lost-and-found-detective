"""Text cleaning for untrusted strings (user input and Gemini output)."""

import re

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_ANGLE = re.compile(r"[<>]")


def clean_text(value: str, max_len: int) -> str:
    """Drop control characters and angle brackets, collapse padding, cap length."""
    return _ANGLE.sub("", _CONTROL.sub("", value)).strip()[:max_len]
