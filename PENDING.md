# PENDING (known limitations and unverified items; kept current, finalized in Task 11)

- Seeding is not race-proof: two serverless cold starts at the same moment could both see no sample rows and insert 12 each. Tables cannot be altered (shared project), so no unique constraint. Mitigation if it happens: delete duplicate `is_sample` rows by hand.
- CHECK constraints and indexes of the `lf_` tables were not inspected (allowed `status`/`state` values unverified).
- Vercel deploy not yet done or tested.
- Rate-limit counters will be per serverless instance (approximate) once added in Task 3.
- Nothing pushed to GitHub: the push was blocked by the permission prompt; the user must push or approve it.
- `gemini-3.8-flash` generateContent timed out repeatedly on 2026-12-09; only `gemini-2.5-flash` was confirmed to work for vision JSON extraction. Final model choice unverified.
- Rate limiter trusts `X-Forwarded-For` (correct on Vercel, spoofable when run locally) and is per instance.
- Intake runs Gemini synchronously inside the request (up to 30 s timeout); no background queue.
- Not built (outside SPEC.md, from the metathinking notes; user decides): owner-clue extraction, blind photo re-check, twin detection/Case Supervisor, 53-case eval set.
- Search similarity is untuned cosine over 12 sample items; thresholds and the labelled evaluation come in Task 5. Top-1 for the keys query was a different-coloured-tag decoy ('green tag' ahead of nothing else), so decoy handling is unverified.
- Embedding backfill runs at startup (up to 50 rows, stops on first Gemini failure); each cold start with missing vectors adds latency.
- `tests/eval_matching.py` (TASKS.md Task 5 done-when: top-3 hit rate text-only vs hybrid) is NOT built. Constants were checked only by eye on the 12 seed items.
- Mixed-modality embeddings: text-only vs text+photo cosine sits lower (0.634 seen for a true keys pair), so reports without photos score 0 on the embedding component. Unfixed.
- Matches are recomputed on every GET (one Gemini session, ~5-9 s) and not stored in `lf_matches`; Task 6 must persist them.
- Gemini function calling verified live on gemini-2.5-flash (2 turns typical); the 3-turn cap and deadline are only unit-tested.
- Seed has no true found pair for 'Keys with red tag'; the decoy regression test adds a synthetic red-tag found item.
