# PROGRESS

Single source of truth for session handoff. A fresh session reads SPEC.md, TASKS.md, this file, then continues at "Current / Next task".
Update this file at the end of EVERY task (and when stopping mid-task): move the task to Completed, set the next one, list known issues.

## Current / Next task
- **Task 4 [SONNET]**: embeddings (gemini-embedding-2), numpy cosine, top-5 search with time/geo filters (see TASKS.md). Also decide the GEMINI_MODEL issue below first.

## Completed
- Task 0 [OPUS]: SPEC.md, CLAUDE.md, TASKS.md. Plan changes: Firestore -> SQLite -> Supabase Postgres behind `storage.py` + numpy cosine; Cloud Run -> Vercel (`app/main.py`, `vercel.json` maxDuration 60).
- Task 1 [SONNET]: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py`), static index (lang, skip link, focus style), SQLite storage skeleton, .gitignore, requirements. 3 tests pass. Commit `833eb17` on local main (not pushed).

- Task 2 [HAIKU, run on Sonnet at user's explicit request]: `seed/make_seed.py` -> `seed/items.json` (12 items, generated images <3 KB, hidden_details on every item, is_sample=true); `app/seed.py` (idempotent startup seeding when no sample rows); Supabase `Storage` (list/get/insert/has_samples, only `lf_items`), `PublicItem` response model, `GET /api/items` and `/api/items/{id}`; tests/fake_storage.py + tests/test_seed.py. Gemini models set: GEMINI_MODEL=gemini-3.8-flash, EMBED_MODEL=gemini-embedding-2 (checked via models API, generateContent JSON mode + embedContent OK; function calling not yet exercised). Supabase round trip on lf_items PASS. 12 sample rows now live in lf_items (embeddings empty: Task 4 backfills).

- Task 3 [SONNET]: `POST /api/items` (multipart, hand-parsed because FastAPI cannot mix a Form model with a File), `app/intake.py` (image sniffed by content, EXIF/GPS stripped by re-encode, resized to 1024px JPEG, token hash), `app/extract.py` (Gemini vision, schema-validated, cleaned, capped; failure -> saved as `extraction: pending`), `app/gemini.py` (shared httpx client, key in header), `app/ratelimit.py` (5/min per IP), `app/sanitize.py`. 10 tests pass (7 new incl. prompt-injection, non-image, EXIF, hidden-detail leak, rate limit). Real call: see Known issues.

## Remaining (see TASKS.md for done-when and tests)
- 4 [SONNET] embeddings + numpy cosine search
- 5 [OPUS] re-rank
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
- **GEMINI_MODEL=gemini-3.8-flash times out (>30 s, also with thinkingLevel low) on both plain text and image calls**; `gemini-2.5-flash` answered in ~1.7 s with valid schema output for the same real call (wallet sample image; injection text ignored). Key works. User must pick the model; intake degrades to `pending` meanwhile. `.env` left unchanged.
- A real test row was created in `lf_items` (is_sample=false) during the live endpoint check; deleting it was blocked, so remove it by hand (id printed in the Task 3 report; title 'Black leather wallet', location 'Library entrance'). A uvicorn process may still run on port 8765.
- Plan: Vercel + Supabase (done in code for storage/config). Embeddings for seed rows not yet computed.
- Gemini model names not yet verified against current docs (Tasks 3/4).
- Rate-limit state is per serverless instance (approximate).
- README is UTF-16, convert in Task 10. Nothing pushed to GitHub.
- User must create: Supabase project + run `db/schema.sql` (written in Task 3), Vercel project env vars.
