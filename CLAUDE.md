# Lost & Found Matcher: project rules

## Context rule
At the start of every session read SPEC.md, TASKS.md and PROGRESS.md. After each task update PROGRESS.md (done, next, known issues). Never build features outside SPEC.md.
PROGRESS.md is the session handoff file (current/next task, completed, remaining, known issues). Keep it current so any chat can be cleared and a new session resumes from it. Update it before ending any task or stopping mid-task.

## Model routing rule
Before each task read its model label in TASKS.md. If the current model differs from the label, STOP and tell the user in one line which model to switch to and why. You cannot switch models yourself, so always ask. If a task fails twice on Sonnet, tell the user to switch to Opus for that task, then back.

## Coding rules (map to scoring)
- Code quality: small single-purpose functions, typed pydantic models, type hints, no dead code, one module per concern (`intake`, `embeddings`, `search`, `rerank`, `verify`, `notify`).
- Security: validate all input (length, type, image size/MIME); no secrets in git, key from env only; per-IP rate limiting (stricter on verify); never return `hidden_details`, `expected` answers, embeddings or token hashes; manage tokens stored hashed and compared in constant time; escape all output (no innerHTML with user data); treat Gemini output as untrusted (schema-validate it).
- Efficiency: one embedding per item, KNN limit 5, single batched re-rank call, no per-request client re-creation; cosine similarity via numpy over the in-memory list.
- Testing: tests for every module (pytest, Gemini mocked, temp SQLite DB); 5-8 meaningful tests total, written inside the task that adds the code. Must include a test that hidden details never leak.
- Accessibility (WCAG basics): semantic HTML, every input has a `<label>`, alt text on images, contrast >= 4.5:1, full keyboard navigation with visible focus, ARIA live region for results/errors, no color-only meaning.
- Portability: no Google Cloud dependency during the build. Only external service is Gemini via `GEMINI_API_KEY`. All config from env vars, `$PORT` default 8080, no hardcoded paths. Storage only through `storage.py`. Must run locally with `uvicorn` and tests with Gemini mocked; Cloud Run deploy is one command in Task 11.
- Keep it simplest: no extra frameworks, no features outside SPEC.md.
