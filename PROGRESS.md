# PROGRESS

## Done
- Task 0: SPEC.md, CLAUDE.md, TASKS.md written. Plan changed: Firestore dropped for SQLite behind `storage.py` + numpy cosine similarity; no GCP dependency until the Task 11 deploy.
- Task 1: FastAPI scaffold (`app/main.py`, `config.py`, `storage.py` SQLite skeleton), static index (lang, skip link, focus style), Dockerfile, .gitignore, requirements. 3 tests pass; uvicorn serves / and /healthz.

## Next
- Task 2 [HAIKU]: seed data, 12 fake items + tiny images.

## Known issues
- Docker not installed here: Dockerfile not build-tested (verify in Task 11 / Cloud Build).
- Local Python is 3.14, Dockerfile uses 3.12.
- SQLite on Cloud Run is per-instance and ephemeral; data reseeds on restart (fine for demo).
- Gemini model names not yet verified against current docs (Task 3/4).
- README.md is UTF-16; convert to UTF-8 in Task 10.
