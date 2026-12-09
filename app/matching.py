"""Agent pipeline for one item: search, deterministic score, Gemini re-rank, supervisor decision."""

from typing import Any

from app.models import MatchCandidate, MatchesResponse
from app.rerank import blend, confirmed_contradictions, rerank, safe_view
from app.scoring import score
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
        points = blend(breakdown.deterministic, ranking, contradictions)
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
        )
        for s in kept
    ]
    return MatchesResponse(
        item_id=item["id"],
        **decision.model_dump(exclude={"note"}),
        note=note,
        reranked=rankings is not None,
        candidates=candidates,
    )
