# TASKS

Tests (5-8 total) are written inside the tasks that add the code. Update PROGRESS.md after each task. Check the model label first (see CLAUDE.md).

Cut order if behind: 1) email notification (in-app only), 2) frontend polish, 3) distance filter (keep time filter). Never cut the deploy, the tests, or the verification step.

## 0. [OPUS] Spec, CLAUDE.md, TASKS.md (11:30-11:50)
- Done when: SPEC.md, CLAUDE.md, TASKS.md, PROGRESS.md exist and user says go.
- Test: None (review by user).

## 1. [SONNET] Scaffold FastAPI + simple frontend + .gitignore (11:50-12:10) [DONE; SQLite/Docker parts superseded by Vercel plan]
- Done when: `uvicorn` serves index page and `/healthz` locally; config from env; skeleton storage in place.
- Test: `pytest tests/test_health.py` (healthz 200, index served).

## 2. [HAIKU] Seed data: 12 fake items JSON plus tiny placeholder images, repo under 10 MB (12:10-12:15)
- Done when: `seed/items.json` has 12 valid items (3 true pairs + decoys), images embedded as small base64 or files < 20 KB each; repo < 10 MB.
- Test: `pytest tests/test_seed.py` (12 items, all validate against item model, image files exist).

## 3. [SONNET] Report intake endpoint (lost/found) with validation, storage save, Gemini vision attributes (12:15-12:40)
- Done when: POST /api/items stores item, returns id+token, attributes extracted; bad input gets 422; public GET hides hidden_details.
- Test: `pytest tests/test_intake.py`: validation rejects bad input; public view never contains hidden_details (mocked Gemini, in-memory fake storage).
- First (platform swap, see PROGRESS.md): replace SQLite `storage.py` with Supabase Postgres `Storage` (same method names), add `db/schema.sql`, `.env.example`, `vercel.json`, `supabase` to requirements, in-memory fake storage for tests, config for `SUPABASE_*`, remove `PORT`/`DATA_DIR`, auto-reseed from `seed/items.json` when `items` is empty.
- Also: strip EXIF (incl. GPS) from images, MIME/size limits, sanitised logging, parameterised SQL (CLAUDE.md security rules).

## 4. [SONNET] Embeddings (gemini-embedding-2), numpy cosine similarity, top-K search with time and location filters (12:40-1:00)
- Done when: one embedding stored per item; search returns top 5 opposite-kind items by cosine similarity after time (and distance) filters.
- Test: `pytest tests/test_search.py`: cosine ranking, time filter and haversine filter on fixtures; one live smoke query with real key.

## 5. [OPUS] Match re-rank: Gemini compares top candidates, returns score with reasons, thresholds (1:00-1:15)
- Done when: Candidates get score+reasons via schema-validated JSON; >=70 matched, 40-69 possible, <40 dropped.
- Test: `pytest tests/test_rerank.py`: threshold bucketing; malformed Gemini output handled safely.

## 6. [OPUS] Ownership verification: questions from hidden details, never leak, score answers, limit attempts (1:15-1:35)
- Done when: Questions served without answers; 3-attempt cap enforced; pass/fail scoring works; fallback if Gemini fails.
- Test: `pytest tests/test_verify.py`: expected/hidden text absent from every response; attempt lock after 3; pass and fail cases.

## 7. [SONNET] Notification and recovery handoff with status flow reported, matched, verified, returned (1:35-1:45)
- Done when: Status transitions enforced; handoff blocked until verified; in-app notifications written to both sides.
- Test: `pytest tests/test_flow.py`: illegal transitions rejected; handoff 403 before verified.
- Also: `DELETE /api/items/{id}` with manage token; expire reports after `RETENTION_DAYS`; contact details only in handoff after verification.

## 8. [SONNET] Frontend: report forms, matches page, verification step, with accessibility (1:45-2:10)
- Done when: Full flow works in browser locally using keyboard only; labels, alt text, focus, contrast OK.
- Test: Manual keyboard walkthrough + `pytest tests/test_static.py` (every input has a label, every img has alt).
- Also: privacy note on report form, sample-data label, not-a-recovery-service disclaimer, short Terms/Privacy section, `textContent` only, no external fonts/CDNs.

## 9. [OPUS] Review pass: security, accessibility, efficiency, test gaps, then fix (2:10-2:30)
- Done when: Findings listed and fixed; rate limit and token checks verified; no secrets in repo.
- Test: Full `pytest`; `git grep -iE 'api[_-]?key|secret'` clean.
- Also: adversarial pass per CLAUDE.md (8 attacks, each marked blocked/not with proving test); every fix names a specific defect, re-run module tests.

## 10. [HAIKU] README, commit messages, LinkedIn post draft (2:30-2:40)
- Done when: README covers what/architecture/run/test/deploy and a "Google services used" section (Gemini API, gemini-embedding-2); post draft saved in `docs/`.
- Test: Read-through; links valid.
- Also: `LICENSE` file added.

## 11. [SONNET] Deploy to Vercel production, test in incognito window, repo checks, submit Attempt 1 (2:40-3:00)
- Done when: Vercel production URL live with env vars set in dashboard; end-to-end flow works in an incognito window; repo public, one branch `main`, < 10 MB; Attempt 1 submitted.
- Test: Full `pytest`; `git branch -a` shows only main; `du -sh .git`; `/healthz` on prod URL; submission confirmed.
- Also: write `PENDING.md` (not done, known limitations, unverified). Do not call unfinished work complete.
