# PROGRESS

Single source of truth for session handoff. A fresh session reads SPEC.md, TASKS.md, this file, then continues at "Current / Next task".
Update this file at the end of EVERY task (and when stopping mid-task): move the task to Completed, set the next one, list known issues.

## Current / Next task
- **Task 6 [OPUS]**: ownership verification (see TASKS.md). Needs `lf_matches` persistence first: Task 5 computes matches per request and stores nothing, so there are no match ids yet.

## Completed
- Task 0 [OPUS]: SPEC.md, CLAUDE.md, TASKS.md. Plan changes: Firestore -> SQLite -> Supabase Postgres behind `storage.py` + numpy cosine; Cloud Run -> Vercel (`app/main.py`, `vercel.json` maxDuration 60).
- Task 1 [SONNET]: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py`), static index (lang, skip link, focus style), SQLite storage skeleton, .gitignore, requirements. 3 tests pass. Commit `833eb17` on local main (not pushed).

- Task 2 [HAIKU, run on Sonnet at user's explicit request]: `seed/make_seed.py` -> `seed/items.json` (12 items, generated images <3 KB, hidden_details on every item, is_sample=true); `app/seed.py` (idempotent startup seeding when no sample rows); Supabase `Storage` (list/get/insert/has_samples, only `lf_items`), `PublicItem` response model, `GET /api/items` and `/api/items/{id}`; tests/fake_storage.py + tests/test_seed.py. Gemini models set: GEMINI_MODEL=gemini-3.8-flash, EMBED_MODEL=gemini-embedding-2 (checked via models API, generateContent JSON mode + embedContent OK; function calling not yet exercised). Supabase round trip on lf_items PASS. 12 sample rows now live in lf_items (embeddings empty: Task 4 backfills).

- Task 3 [SONNET]: `POST /api/items` (multipart, hand-parsed because FastAPI cannot mix a Form model with a File), `app/intake.py` (image sniffed by content, EXIF/GPS stripped by re-encode, resized to 1024px JPEG, token hash), `app/extract.py` (Gemini vision, schema-validated, cleaned, capped; failure -> saved as `extraction: pending`), `app/gemini.py` (shared httpx client, key in header), `app/ratelimit.py` (5/min per IP), `app/sanitize.py`. 10 tests pass (7 new incl. prompt-injection, non-image, EXIF, hidden-detail leak, rate limit). Real call: see Known issues.
- Task 4 [SONNET]: `app/embeddings.py` (one 768-dim embedding per item, text+photo, `backfill` at startup), `app/search.py` (opposite kind, found within 0-14 days after lost, 25 km cap when both have coords, numpy cosine, top 5), storage `set_embedding/list_unembedded/list_candidates`, `owner_clues` added to extraction (hidden from PublicItem; `contains_pii` already existed from Task 3; both in `attributes` jsonb, no migration per user choice). GEMINI_MODEL=gemini-2.5-flash. 13 tests pass. Live: 12 seed rows backfilled; lost wallet, phone, earbuds, keys each ranked a found item first (top-1 for 4 of 6 lost items had a true pair; ID card/umbrella have no pair).
- Task 5 [OPUS]: `app/scoring.py` (pure deterministic score 0.50 embedding/0.20 location/0.15 time/0.15 category + vetoes), `app/rerank.py` (Gemini function calling, tools get_candidate_details/compare_attributes/submit_rerank, max 3 turns, 40 s deadline, validated/capped/cleaned, downgrade-only blend, confirmed colour/brand contradiction cap 54, safe projection without hidden_details/owner_clues/contact), `app/supervisor.py` (abstain/twin_alert/high/medium on integer points; fallback caps at medium), `app/matching.py` pipeline, `GET /api/items/{id}/matches` (X-Manage-Token, constant-time hash compare, same 404 for wrong token/unknown id, 10/min). PII candidates shown as a placeholder. 49 tests pass. Live (gemini-2.5-flash): keys 5.7 s -> green-tag decoy det 75, rerank 10, colour contradiction confirmed, final 49 possible, decision abstain; earbuds 4.7 s -> det 84, rerank 95, final 84 matched, decision high. HTTP: 8.7 s.

## Remaining (see TASKS.md for done-when and tests)
- 6 [OPUS] ownership verification
- 7 [SONNET] status flow, notifications, handoff
- 8 [SONNET] frontend + accessibility
- 9 [OPUS] review pass
- 10 [HAIKU] README, LinkedIn draft
- 11 [SONNET] final Vercel deploy, incognito check, repo checks, submit Attempt 1

## Standing rules added
- CLAUDE.md now has Security/Privacy/Legal/Adversarial/Iteration rules applied in every task. TASKS.md 3,7,8,9,10,11 carry the matching 'Also:' lines (EXIF strip, delete endpoint + retention, privacy note + disclaimers, adversarial pass, LICENSE, PENDING.md).

## Strategy integration (done)
- `docs/strategy.md` added; SPEC.md gained an "Evaluator strategy" section and code-computed scoring (Task 5 changed: Gemini explains, never scores). TASKS.md 3,4,5,8,9,10 carry "Strategy:" lines. Real Supabase schema documented in `docs/schema.md` (lf_ tables; differs from earlier draft).

## Definition of done
- Every task follows the 7-step checklist in CLAUDE.md before commit. Task 2 was re-checked against it: lint fixed, test dependency-override leak fixed, list limit added, real endpoints exercised. Open limitations live in `PENDING.md`.

## Known issues
- **Mixed-modality recall gap (found in Task 5 live check):** a text-only report vs a photo seed item had cosine 0.634, below SIM_FLOOR 0.75, so embedding score 0. A real red-tag keys report scored det 49 even though Gemini gave 100; downgrade-only blend keeps it at 49 (abstain). Fix needs a user decision (separate floor per modality, text-only second embedding, or letting Gemini raise the score).
- (resolved: user switched to gemini-2.5-flash) earlier gemini-3.8-flash timed out (>30 s, also with thinkingLevel low) on both plain text and image calls**; `gemini-2.5-flash` answered in ~1.7 s with valid schema output for the same real call (wallet sample image; injection text ignored). Key works. User must pick the model; intake degrades to `pending` meanwhile. `.env` left unchanged.
- Task 3 live-check test row is gone (no non-sample rows in lf_items as of Task 4). A uvicorn process may still run on port 8765; stop it if so.
- Plan: Vercel + Supabase (done in code for storage/config). Embeddings for seed rows not yet computed.
- Gemini model names not yet verified against current docs (Tasks 3/4).
- Rate-limit state is per serverless instance (approximate).
- README is UTF-16, convert in Task 10. Nothing pushed to GitHub.
