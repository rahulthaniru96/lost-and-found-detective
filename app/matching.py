"""Agent pipeline for one item: search, deterministic score, Gemini re-rank, supervisor decision."""

from typing import Any

from app import flow, notify
from app.models import MatchCandidate, MatchCase, MatchesResponse
from app.rerank import blend, confirmed_contradictions, rerank, safe_view
from app.scoring import score, veto
from app.search import top_matches
from app.storage import Storage
from app.supervisor import decide, status_for

FALLBACK_NOTE = "AI re-rank unavailable: deterministic score only, confidence capped at medium."
PENDING_NOTE = "This report is still being indexed. Check again shortly."
PII_TITLE = "Item withheld: may contain personal data"


def _public_candidate(row: dict[str, Any], **fields: Any) -> MatchCandidate:
    """PII items show no title, attributes, reasons or differences; nothing private ever leaves."""
    if (row.get("attributes") or {}).get("contains_pii"):
        fields |= {"reasons": [], "distinguishing_differences": []}
        return MatchCandidate(
            id=row["id"],
            title=PII_TITLE,
            category=row.get("category"),
            attributes={},
            event_time=row["event_time"],
            pii_withheld=True,
            **fields,
        )
    view = safe_view(row)
    return MatchCandidate(
        id=row["id"],
        title=view["title"],
        category=view["category"],
        attributes=view["attributes"],
        location_text=view["location_text"],
        event_time=row["event_time"],
        pii_withheld=False,
        **fields,
    )


def _merged_state(old: dict[str, Any] | None, fresh: str) -> str:
    """Stored state never moves backwards: a matched pair stays matched even if a recompute scores lower."""
    return "matched" if old and old["state"] == "matched" else fresh


def persist(
    storage: Storage, item: dict[str, Any], kept: list[dict[str, Any]], reranked: bool
) -> dict[str, dict[str, Any]]:
    """Upsert kept candidates into lf_matches; returns every stored match keyed by the other item's id.
    Closed matches (verified, returned, rejected) are never rewritten. Notifies once per new matched pair.
    Without Gemini's re-check a pair is stored as "possible" at most: state never moves back, so a code-only
    "matched" would be permanent."""
    me, other = (
        ("lost_item_id", "found_item_id") if item["kind"] == "lost" else ("found_item_id", "lost_item_id")
    )
    stored = {str(m[other]): m for m in storage.list_item_matches(str(item["id"]))}
    for s in kept:
        other_id = str(s["row"]["id"])
        old = stored.get(other_id)
        if old and old["state"] not in flow.OPEN_MATCH:
            continue
        fresh = status_for(s["points"])
        state = _merged_state(old, fresh if reranked or fresh != "matched" else "possible")
        row = {me: str(item["id"]), other: other_id, "score": s["points"], "state": state,
               "reasons": {"reasons": s["reasons"], "breakdown": s["breakdown"]}}  # fmt: skip
        stored[other_id] = storage.upsert_match(row)
        for side in (item, s["row"]):
            if side["status"] == "reported":
                storage.set_item_status(str(side["id"]), "matched")
                side["status"] = "matched"
        if state == "matched" and not (old and old["state"] == "matched"):
            notify.notify_both(storage, stored[other_id], notify.MATCH_FOUND)
    return stored


def find_matches(storage: Storage, item: dict[str, Any]) -> MatchesResponse:
    if not item.get("embedding"):
        decision = decide([])
        return MatchesResponse(
            item_id=item["id"],
            **decision.model_dump(exclude={"note"}),
            note=PENDING_NOTE,
            reranked=False,
            candidates=[],
        )
    pool = storage.list_candidates("found" if item["kind"] == "lost" else "lost")
    by_id = {str(c["id"]): c for c in pool}
    hits = top_matches(item, pool)
    rows = [by_id[str(h["id"])] for h in hits]
    rankings = rerank(item, rows) if rows else None
    scored = []
    for hit, row in zip(hits, rows, strict=True):
        breakdown = score(item, row, hit["similarity"])
        ranking = (rankings or {}).get(str(row["id"]))
        diffs = ranking.distinguishing_differences if ranking else []
        contradictions = confirmed_contradictions(diffs, item, row)
        points = blend(breakdown.deterministic, ranking, contradictions, veto(item, row))
        scored.append(
            {
                "row": row,
                "points": points,
                "attributes": safe_view(row)["attributes"],
                "breakdown": {
                    **breakdown.model_dump(),
                    "rerank": ranking.score if ranking else None,
                    "final": points,
                    "contradictions": contradictions,
                },
                "reasons": ranking.reasons if ranking else [],
                "differences": diffs,
            }
        )
    kept = sorted((s for s in scored if status_for(s["points"]) != "dropped"), key=lambda s: -s["points"])
    for s in kept:  # PII candidates must not shape the public twin question
        if (s["row"].get("attributes") or {}).get("contains_pii"):
            s["attributes"] = {}
    stored = persist(storage, item, kept, reranked=rankings is not None)
    decision = decide(kept, checked=rankings is not None)
    note = FALLBACK_NOTE if rows and rankings is None else decision.note
    candidates = [
        _public_candidate(
            s["row"],
            score=s["points"],
            status=status_for(s["points"]),
            breakdown=s["breakdown"],
            reasons=s["reasons"],
            distinguishing_differences=s["differences"],
            match_id=stored[str(s["row"]["id"])]["id"],
            state=stored[str(s["row"]["id"])]["state"],
        )
        for s in kept
    ]
    cases = [
        MatchCase(match_id=m["id"], other_item_id=other_id, score=m["score"], state=m["state"])
        for other_id, m in stored.items()
    ]
    return MatchesResponse(
        item_id=item["id"],
        **decision.model_dump(exclude={"note"}),
        note=note,
        reranked=rankings is not None,
        candidates=candidates,
        cases=cases,
    )
