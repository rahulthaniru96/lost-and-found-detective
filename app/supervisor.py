"""Case supervisor: turns ranked candidates into exactly one decision.

Plain code on integer points (0-100), so boundaries are exact. Confidence comes from the score and the
margin to the runner-up (external signals), never from a model's opinion of itself.
"""

from typing import Any, Literal

from pydantic import BaseModel

ABSTAIN_BELOW = 55
TWIN_MIN = 70
TWIN_MARGIN = 5  # top two closer than this look like twins
HIGH_MIN = 75
HIGH_MARGIN = 10
MATCHED_MIN = 70
POSSIBLE_MIN = 40

DecisionKind = Literal["abstain", "twin_alert", "high", "medium"]
Band = Literal["high", "medium", "low"]
BAND: dict[str, Band] = {"abstain": "low", "twin_alert": "medium", "high": "high", "medium": "medium"}
NO_CANDIDATE = "No plausible candidate yet."
GENERIC_QUESTION = "Describe one mark only the owner would know, such as a scratch, sticker or engraving."


class Decision(BaseModel):
    decision: DecisionKind
    band: Band
    top: int | None
    margin: int | None
    question: str | None = None
    note: str | None = None


def status_for(points: int) -> Literal["matched", "possible", "dropped"]:
    if points >= MATCHED_MIN:
        return "matched"
    return "possible" if points >= POSSIBLE_MIN else "dropped"


def _value(attrs: dict[str, Any], key: str) -> str:
    v = attrs.get(key)
    return ", ".join(v) if isinstance(v, list) else str(v or "").strip()


def twin_question(a: dict[str, Any], b: dict[str, Any]) -> str:
    """One disambiguating question from PUBLIC attributes that differ between the top two."""
    for key, label in (("color", "colour"), ("brand", "brand"), ("distinguishing", "detail")):
        x, y = _value(a, key), _value(b, key)
        if x and y and x.casefold() != y.casefold():
            return f"Two found items look almost the same. Which {label} is yours: {x} or {y}?"
    return GENERIC_QUESTION


def _pick(top: int, margin: int) -> DecisionKind:
    if top < ABSTAIN_BELOW:
        return "abstain"
    if top >= TWIN_MIN and margin < TWIN_MARGIN:
        return "twin_alert"
    if top >= HIGH_MIN and margin >= HIGH_MARGIN:
        return "high"
    return "medium"


def decide(ranked: list[dict[str, Any]], checked: bool = True) -> Decision:
    """`ranked` items need `points` and public `attributes`. `checked` is False when only code scored them."""
    if not ranked:
        return Decision(
            decision="abstain", band="low", top=None, margin=None, note="No plausible candidate yet."
        )
    ordered = sorted(ranked, key=lambda c: c["points"], reverse=True)
    top = ordered[0]["points"]
    margin = top - (ordered[1]["points"] if len(ordered) > 1 else 0)
    kind = _pick(top, margin)
    note = None
    if kind == "high" and not checked:
        kind, note = "medium", "AI re-check unavailable, so confidence is capped at medium."
    question = None
    if kind == "twin_alert":
        question = twin_question(ordered[0].get("attributes") or {}, ordered[1].get("attributes") or {})
    return Decision(decision=kind, band=BAND[kind], top=top, margin=margin, question=question, note=note)
