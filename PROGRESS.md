# PROGRESS

Single source of truth for session handoff. A fresh session reads SPEC.md, TASKS.md, this file, then continues at "Current / Next task".
Update this file at the end of EVERY task (and when stopping mid-task): move the task to Completed, set the next one, list known issues.

## Current / Next task
- **Task 2 [HAIKU]**: seed data, 12 fake items JSON + tiny placeholder images (repo < 10 MB). Not started.
- Switch model first if the label differs (see CLAUDE.md model routing rule).

## Completed
- Task 0 [OPUS]: SPEC.md, CLAUDE.md, TASKS.md. Plan change: Firestore dropped for SQLite behind `storage.py` + numpy cosine; no GCP until Task 11 deploy.
- Task 1 [SONNET]: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py`), static index (lang, skip link, focus style), Dockerfile, .gitignore, requirements. 3 tests pass. Commit `833eb17` on local main (not pushed).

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
- 11 [SONNET] final Cloud Run deploy, repo checks, submit

## Standing rules added
- CLAUDE.md now has Security/Privacy/Legal/Adversarial/Iteration rules applied in every task. TASKS.md 3,7,8,9,10,11 carry the matching 'Also:' lines (EXIF strip, delete endpoint + retention, privacy note + disclaimers, adversarial pass, LICENSE, PENDING.md).

## Known issues
- Docker not installed on this machine: Dockerfile never build-tested (verify in Task 11).
- Local Python 3.14, Dockerfile uses 3.12.
- Gemini model names not yet verified against current docs (Tasks 3/4).
- SQLite on Cloud Run is ephemeral; reseeds on restart (demo only).
- README.md is UTF-16; convert to UTF-8 in Task 10.
- Nothing pushed to GitHub yet.
