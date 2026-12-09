# PROGRESS

Single source of truth for session handoff. A fresh session reads SPEC.md, TASKS.md, this file, then continues at "Current / Next task".
Update this file at the end of EVERY task (and when stopping mid-task): move the task to Completed, set the next one, list known issues.

## Current / Next task
- **Task 8 [SONNET]** frontend + accessibility (see TASKS.md).

## Completed
- Task 0 [OPUS]: SPEC.md, CLAUDE.md, TASKS.md. Plan changes: Firestore -> SQLite -> Supabase Postgres behind `storage.py` + numpy cosine; Cloud Run -> Vercel (`app/main.py`, `vercel.json` maxDuration 60).
- Task 1 [SONNET]: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py`), static index (lang, skip link, focus style), SQLite storage skeleton, .gitignore, requirements. 3 tests pass. Commit `833eb17` on local main (not pushed).

- Task 2 [HAIKU, run on Sonnet at user's explicit request]: `seed/make_seed.py` -> `seed/items.json` (12 items, generated images <3 KB, hidden_details on every item, is_sample=true); `app/seed.py` (idempotent startup seeding when no sample rows); Supabase `Storage` (list/get/insert/has_samples, only `lf_items`), `PublicItem` response model, `GET /api/items` and `/api/items/{id}`; tests/fake_storage.py + tests/test_seed.py. Gemini models set: GEMINI_MODEL=gemini-3.8-flash, EMBED_MODEL=gemini-embedding-2 (checked via models API, generateContent JSON mode + embedContent OK; function calling not yet exercised). Supabase round trip on lf_items PASS. 12 sample rows now live in lf_items (embeddings empty: Task 4 backfills).

- Task 3 [SONNET]: `POST /api/items` (multipart, hand-parsed because FastAPI cannot mix a Form model with a File), `app/intake.py` (image sniffed by content, EXIF/GPS stripped by re-encode, resized to 1024px JPEG, token hash), `app/extract.py` (Gemini vision, schema-validated, cleaned, capped; failure -> saved as `extraction: pending`), `app/gemini.py` (shared httpx client, key in header), `app/ratelimit.py` (5/min per IP), `app/sanitize.py`. 10 tests pass (7 new incl. prompt-injection, non-image, EXIF, hidden-detail leak, rate limit). Real call: see Known issues.
- Task 4 [SONNET]: `app/embeddings.py` (one 768-dim embedding per item, text+photo, `backfill` at startup), `app/search.py` (opposite kind, found within 0-14 days after lost, 25 km cap when both have coords, numpy cosine, top 5), storage `set_embedding/list_unembedded/list_candidates`, `owner_clues` added to extraction (hidden from PublicItem; `contains_pii` already existed from Task 3; both in `attributes` jsonb, no migration per user choice). GEMINI_MODEL=gemini-2.5-flash. 13 tests pass. Live: 12 seed rows backfilled; lost wallet, phone, earbuds, keys each ranked a found item first (top-1 for 4 of 6 lost items had a true pair; ID card/umbrella have no pair).
- Task 5 [OPUS]: `app/scoring.py` (pure deterministic score 0.50 embedding/0.20 location/0.15 time/0.15 category + vetoes), `app/rerank.py` (Gemini function calling, tools get_candidate_details/compare_attributes/submit_rerank, max 3 turns, 40 s deadline, validated/capped/cleaned, downgrade-only blend, confirmed colour/brand contradiction cap 54, safe projection without hidden_details/owner_clues/contact), `app/supervisor.py` (abstain/twin_alert/high/medium on integer points; fallback caps at medium), `app/matching.py` pipeline, `GET /api/items/{id}/matches` (X-Manage-Token, constant-time hash compare, same 404 for wrong token/unknown id, 10/min). PII candidates shown as a placeholder. 49 tests pass. Live (gemini-2.5-flash): keys 5.7 s -> green-tag decoy det 75, rerank 10, colour contradiction confirmed, final 49 possible, decision abstain; earbuds 4.7 s -> det 84, rerank 95, final 84 matched, decision high. HTTP: 8.7 s.

- Task 6 [OPUS]: Step 0 calibration: embedding part is linear cosine -> 0-1, 0.55-0.90 both photos, 0.45-0.80 otherwise (regression test for the 0.634 text-vs-photo keys case). Capped promotion in `blend` (code >= 35, no veto/contradiction, rerank >= 85 -> exactly 40 "possible"). Matches upserted into `lf_matches` on GET matches (state never moves back; closed matches never rewritten; `cases` lists them). `app/flow.py` (status rules), `app/verify.py` (Gemini questions + scoring, leak filter, injection guard, word-overlap fallback), `app/claims.py` (start, answer, handoff, confirm-return; same 404 for wrong/other-party token), `app/notify.py`. Endpoints: `/api/matches/{id}/verification/start|answer`, `/handoff`, `/confirm-return`, `/api/items/{id}/notifications`. 59 tests pass. Live (gemini-2.5-flash, 2026-12-09): question generation 1.1-2.5 s; scoring 1.1-2.4 s (right answers 1.0, injection 0.0, wrong 0.0 with the code guard off); HTTP answer call 4-8.5 s (Supabase round trips); full flow found+lost report -> match -> injection fail -> wrong fail -> pass -> handoff both sides -> return by finder worked; no secret or contact in any pre-pass response. Test rows deleted afterwards. Honest caveats: the passing live run used 3 generic questions (stored under an earlier, stricter filter and reused by design); with the final filter, direct runs still often replace Gemini's questions with generic ones. No MATCH_FOUND fired live (true bottle pair capped at 54 by the "navy" vs "dark blue" colour check), so the match-created notification is only unit-tested. Notifications fire on `matched` (>=70, per SPEC), not on every stored `possible` match: user may overrule. Follow-up fix: without Gemini re-rank a pair is stored as `possible` at most (state never moves back, so a code-only `matched` would be permanent); 60 tests.

- Task 7 [SONNET]: `DELETE /api/items/{id}` (204; wrong/other-party token 404, missing/short header 422; 5/min; cascades matches, attempts, notifications). Expiry: every read already filtered `expires_at > now`; now `delete_expired()` also purges on each report creation (request-time, no cron); FakeStorage filters expiry too. Attempt race closed: `Storage.claim_attempt` claims the slot before scoring (conditional UPDATE on the unfilled row, or INSERT guarded by new unique index on (match_id, attempt_no), applied to Supabase by hand); loser gets 409; claimed-but-unscored counts as failed. 63 tests pass. Live: DELETE 422/422/404/204/404, cascade confirmed, duplicate slot returns None; test rows removed, 12 seed rows left. Not done: purge only runs on report creation; concurrency tested on the fake store (not real Postgres under load).

## Remaining (see TASKS.md for done-when and tests)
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
- Calibration side effect (measured on seed, code score only): unrelated photo pairs rise ~20-28 points (e.g. wallet vs phone 56 -> ~78, phone vs bottle 49 -> ~73), but a code-only result is stored as "possible" at most, so decoys cannot become a permanent "matched" during a Gemini outage. Gemini re-rank lowers them when it works. Retune ranges on a labelled set.
- Colour contradiction check compares strings: live "navy blue" vs "dark blue" counted as a confirmed colour contradiction and capped a true pair at 54 (possible, no match notification).
- (resolved: user switched to gemini-2.5-flash) earlier gemini-3.8-flash timed out (>30 s, also with thinkingLevel low) on both plain text and image calls**; `gemini-2.5-flash` answered in ~1.7 s with valid schema output for the same real call (wallet sample image; injection text ignored). Key works. User must pick the model; intake degrades to `pending` meanwhile. `.env` left unchanged.
- Task 3 live-check test row is gone (no non-sample rows in lf_items as of Task 4). A uvicorn process may still run on port 8765; stop it if so.
- Plan: Vercel + Supabase (done in code for storage/config). Embeddings for seed rows not yet computed.
- Gemini model names not yet verified against current docs (Tasks 3/4).
- Rate-limit state is per serverless instance (approximate).
- README is UTF-16, convert in Task 10. Nothing pushed to GitHub.
