# PROGRESS

Single source of truth for session handoff. A fresh session reads SPEC.md, TASKS.md, this file, then continues at "Current / Next task".
Update this file at the end of EVERY task (and when stopping mid-task): move the task to Completed, set the next one, list known issues.

## Current / Next task
- **Task 2 [HAIKU]**: seed data, 12 fake items JSON + tiny placeholder images (repo < 10 MB). Not started.
- Switch model first if the label differs (see CLAUDE.md model routing rule).

## Completed
- Task 0 [OPUS]: SPEC.md, CLAUDE.md, TASKS.md. Plan changes: Firestore -> SQLite -> Supabase Postgres behind `storage.py` + numpy cosine; Cloud Run -> Vercel (`app/main.py`, `vercel.json` maxDuration 60).
- Task 1 [SONNET]: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py`), static index (lang, skip link, focus style), SQLite storage skeleton, .gitignore, requirements. 3 tests pass. Commit `833eb17` on local main (not pushed).

## Remaining (see TASKS.md for done-when and tests)
- 2 [HAIKU] seed data
- 3 [SONNET] intake endpoint + Gemini vision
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

## Known issues
- PLAN CHANGE (organizers confirmed any public link is accepted): Vercel instead of Cloud Run; Supabase Postgres instead of SQLite. Dockerfile/.dockerignore deleted. Current code (`app/storage.py` SQLite, `config.py` PORT/DATA_DIR) is still the old skeleton; swapped at the start of Task 3 (see TASKS.md "First:" line). `tests/test_health.py` storage test must be updated then.
- Gemini model names not yet verified against current docs (Tasks 3/4).
- Rate-limit state is per serverless instance (approximate).
- README is UTF-16, convert in Task 10. Nothing pushed to GitHub.
- User must create: Supabase project + run `db/schema.sql` (written in Task 3), Vercel project env vars.
