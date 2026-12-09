# SPEC: AI Lost & Found Matcher (PromptWars)

Problem statement (build exactly this, nothing outside it):
"Develop an AI-powered Lost & Found platform that intelligently matches lost and found items using images, descriptions, timestamps, and locations. The system should autonomously identify potential matches, verify ownership through relevant questions, notify users, and facilitate item recovery through an agentic workflow."

Scoring (equal weight): Code Quality, Security, Efficiency, Testing, Accessibility, Problem Statement Alignment.

## Stack
Python 3.12 + FastAPI, plain HTML/CSS/JS frontend served by FastAPI, SQLite (stdlib `sqlite3`) behind a small `storage` module, numpy cosine similarity for vector search, Gemini API (vision, structured JSON output, function calling), gemini-embedding-2 (image+text).
Only external dependency: Gemini API via `GEMINI_API_KEY` (free AI Studio key). No cloud account needed to build, run or test.
Deployment-agnostic and container-ready: Dockerfile, listens on `$PORT` (default 8080), all config from env vars (`GEMINI_API_KEY`, `GEMINI_MODEL`, `EMBED_MODEL`, `DATA_DIR` default `./data`), no hardcoded paths. Dev: `uvicorn` locally; tests with Gemini mocked. Final Cloud Run deploy (one command) only in Task 11; nothing else depends on it.
Model names live in env vars (`GEMINI_MODEL`, `EMBED_MODEL`); verify current names against Google docs in Task 3/4 before first use. API key from env `GEMINI_API_KEY` only.
Fake data only. No accounts or login.

## Actors and access (no login)
- Reporter of a LOST item (later "claimant").
- Reporter of a FOUND item (later "finder"). Finder supplies hidden details.
- Each created item returns a random `manage_token` (shown once, kept in browser localStorage). Token required for: viewing matches, verification, handoff of that item. Stored hashed (SHA-256). Replaces accounts.

## User flows
1. Report found item: photo + description + where/when found + optional hidden details ("what only the owner would know", e.g. inside note, scratch, lock screen). Hidden details are never shown to anyone via the API.
2. Report lost item: photo (optional) + description + where/when lost.
3. After intake the agent runs automatically; reporter sees "Matches" page with ranked candidates (score, reasons, public attributes only).
4. Claimant picks a match, clicks "Verify ownership": gets 3 questions generated from the finder's hidden details, answers them, max 3 attempts total.
5. On pass: status becomes `verified`, finder and claimant get in-app notifications, handoff info (pickup location label + fake contact code) is revealed. Either side confirms `returned`.

## Data model (SQLite, one table per collection; JSON columns for nested fields)
- `items/{id}`: kind(`lost|found`), status(`reported|matched|verified|returned`), title, description, attributes{category,color,brand,material,distinguishing[]}, location{lat,lng,label}, event_time, image_path, embedding(JSON float list), hidden_details(found only; server-side only), token_hash, created_at.
- `matches/{id}`: lost_id, found_id, score(0-100), reasons[], status(`proposed|verifying|verified|failed|returned`), created_at.
- `verifications/{match_id}`: questions[{id,text,expected}] (`expected` server-side only), attempts, max_attempts=3, passed(bool).
- `notifications/{id}`: item_id, text, created_at, read.
Public item view = item minus `hidden_details`, `embedding`, `token_hash`.
`storage.py` exposes a small interface (`save_item`, `get_item`, `list_items(kind)`, `save_match`, `get_match`, `update_match`, `save_verification`, `get_verification`, `add_notification`, `list_notifications`) so the backing store can be swapped later. Image files saved under `DATA_DIR/images`.

## API
- `GET /healthz`
- `POST /api/items` multipart/JSON (validated, size/type-limited image) -> `{id, manage_token}`; triggers agent.
- `GET /api/items/{id}` public view.
- `GET /api/items/{id}/matches` (token) ranked matches.
- `POST /api/matches/{id}/verify/start` (token) -> questions (no answers).
- `POST /api/matches/{id}/verify/answer` (token) `{answers[]}` -> `{passed, attempts_left}` (never echoes expected).
- `GET /api/matches/{id}/handoff` (token, only if verified).
- `POST /api/matches/{id}/return` (token) -> status `returned`.
- `GET /api/items/{id}/notifications` (token).
- `DELETE /api/items/{id}` (token) deletes the report and its image (privacy).
Privacy/legal: approximate location only; EXIF stripped from uploads; reports expire after `RETENTION_DAYS` (env, default 30); privacy note on report form; contact details released only in `handoff` after verification; sample-data and not-a-recovery-service disclaimers in UI; `LICENSE` file and short Terms/Privacy section. See CLAUDE.md security rules.
- Rate limit (per IP) on all POSTs; stricter on verify/answer.

## Agent workflow
1. Intake: validate (pydantic), store item, save image.
2. Attribute extraction: Gemini vision + structured JSON schema -> attributes.
3. Embedding: gemini-embedding-2 on image+text -> store vector.
4. Candidate search: load opposite-`kind` items from storage, filter by time window (found after lost, within N days) and distance (haversine), then numpy cosine similarity over the in-memory list. Top 5. (Fine for 12-50 items; faster than a vector DB, easy to test.)
5. Re-rank: Gemini (function calling: tool `get_item(id)`; may call `search_candidates` once with relaxed filters) returns per-candidate score 0-100 + reasons JSON. Thresholds: >=70 `matched` (notify), 40-69 shown as "possible", <40 dropped.
6. Verification: Gemini generates 3 questions from the found item's hidden details (question text only, expected answers stored server-side).
7. Answer scoring: Gemini compares each answer to expected, returns 0-1; pass if mean >=0.7 and no more than one question below 0.4. Cap 3 attempts, then match locked. Fallback if Gemini fails: normalized string overlap.
8. Notify: write in-app notifications to both parties.
9. Handoff: reveal pickup label + contact code; both sides can mark `returned`.

## MVP vs cut
MVP: everything above with in-app notifications, time filter, distance filter, simple clean accessible UI, rate limit, tests, Cloud Run deploy.
Cut order if behind: 1) email notification (in-app only, already default), 2) frontend polish, 3) distance filter (keep time filter). Never cut deploy, tests, verification.
Out of scope: accounts, chat, payments, admin, maps, real email/SMS, multi-language.

## Seed data
12 fake items (6 lost, 6 found, 3 true pairs plus decoys) as `seed/items.json` with tiny images (<20 KB each). Loaded at startup when the DB is empty (container storage is ephemeral on Cloud Run).

## Deployment and repo checklist
- [ ] Local: `uvicorn app.main:app` works; `docker build` + `docker run -e PORT=8080` works.
- [ ] Task 11 only: one command `gcloud run deploy --source . --allow-unauthenticated --set-env-vars GEMINI_API_KEY=...` (or Secret Manager); app binds `$PORT`.
- [ ] Public URL opened in a private window works end to end. Known limit: SQLite on Cloud Run is per-instance and resets on restart (demo only; reseeds on start).
- [ ] Repo public, single branch `main`, < 10 MB, `.gitignore` (venv, `.env`, `__pycache__`, creds), no secrets (grep for keys).
- [ ] README: what, architecture, run, test, deploy, assumptions.
- [ ] Tests pass (`pytest`), a11y checked by keyboard.
