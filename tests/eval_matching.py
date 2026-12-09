"""Deterministic evaluation over tests/eval_fixture.json. Run: python -m tests.eval_matching

Gemini is mocked: the re-rank and answer grading are switched off (so the code-only fallbacks run, as when
Gemini is down), and embeddings are a word-hash stand-in. The numbers therefore measure the real search,
scoring, supervisor, PII handling and verification code on lexical overlap, not Gemini's embedding quality.
"""

import hashlib
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app import gemini, verify
from app.main import app, get_storage
from app.matching import PII_TITLE, find_matches
from tests.fake_storage import FakeStorage

FIXTURE = Path(__file__).with_name("eval_fixture.json")
TINY_IMAGE = "iVBORw0KGgo="  # stands in for the photo on PII items, so withholding it is actually tested


def hashed_embedding(parts: list[dict]) -> list[float]:
    """Deterministic bag-of-words vector (feature hashing) in place of gemini-embedding-2."""
    vec = [0.0] * gemini.EMBED_DIM
    text = " ".join(p.get("text", "") for p in parts).lower()
    for word in re.findall(r"[a-z0-9]+", text):
        if len(word) > 2:
            vec[int(hashlib.sha256(word.encode()).hexdigest(), 16) % gemini.EMBED_DIM] += 1.0
    return vec


def gemini_off(*_args, **_kwargs):
    raise ValueError("Gemini mocked off for evaluation")


def build(storage: FakeStorage, items: dict) -> dict[str, str]:
    now = datetime.now(UTC)
    ids = {}
    for key, raw in items.items():
        vision = raw["vision"]
        row = {k: v for k, v in raw.items() if k not in ("vision", "hours_ago")}
        row |= {
            "attributes": {"contains_pii": False, **vision},
            "event_time": (now - timedelta(hours=raw["hours_ago"])).isoformat(),
            "is_sample": True,
            "manage_token_hash": "x",
            "image_mime": "image/jpeg" if vision.get("contains_pii") else None,
            "image_b64": TINY_IMAGE if vision.get("contains_pii") else None,
        }
        row["embedding"] = hashed_embedding([{"text": f"{row['title']}. {row['description']}"}])
        ids[key] = storage.insert_item(row)
    return ids


def run() -> list[tuple[str, int, int]]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    gemini.generate_json = gemini.generate_with_tools = gemini_off
    storage = FakeStorage()
    ids = build(storage, data["items"])
    row = {r["id"]: r for r in storage.rows}
    match = lambda key: find_matches(storage, row[ids[key]])  # noqa: E731
    cases = data["cases"]

    top1 = sum(
        bool(r.candidates) and str(r.candidates[0].id) == ids[found]
        for lost, found in cases["true_pairs"]
        for r in [match(lost)]
    )
    abstain = sum(match(lost).decision == "abstain" for lost in cases["no_match"])
    twins = sum(match(t[0]).decision == "twin_alert" for t in cases["twins"])

    app.dependency_overrides[get_storage] = lambda: storage
    client = TestClient(app)
    pii = 0
    for lost, found in cases["pii"]:
        shown = [c for c in match(lost).candidates if str(c.id) == ids[found]]
        withheld_in_matches = bool(shown) and all(c.pii_withheld and c.title == PII_TITLE for c in shown)
        photo_withheld = client.get(f"/api/items/{ids[found]}/image").status_code == 404
        pii += withheld_in_matches and photo_withheld
    app.dependency_overrides.clear()

    def accepted(claim: dict) -> bool:
        qas, _ = verify.make_questions(row[ids[claim["found"]]])
        scores, _ = verify.score_answers(row[ids[claim["found"]]]["hidden_details"], qas, claim["answers"])
        return verify.passes(scores)

    fraud = sum(accepted(c) for c in cases["fraud_claims"])
    owners = sum(accepted(c) for c in cases["owner_claims_control"])
    return [
        ("Top-1 hit rate (true pairs)", top1, len(cases["true_pairs"])),
        ("Abstention accuracy (no true match)", abstain, len(cases["no_match"])),
        ("Twin-alert rate (near-identical pairs)", twins, len(cases["twins"])),
        ("PII catch rate (photo + match view withheld)", pii, len(cases["pii"])),
        ("False-claim acceptance (lower is better)", fraud, len(cases["fraud_claims"])),
        ("Control: owner stating the hidden detail accepted", owners, len(cases["owner_claims_control"])),
    ]


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    print("| Metric | Result | Rate |\n|---|---|---|")
    for name, hit, total in run():
        print(f"| {name} | {hit}/{total} | {100 * hit / total:.0f}% |")
