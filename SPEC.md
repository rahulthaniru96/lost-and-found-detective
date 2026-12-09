# SPEC: AI Lost & Found Matcher (PromptWars)

Problem statement (build exactly this, nothing outside it):
"Develop an AI-powered Lost & Found platform that intelligently matches lost and found items using images, descriptions, timestamps, and locations. The system should autonomously identify potential matches, verify ownership through relevant questions, notify users, and facilitate item recovery through an agentic workflow."

Scoring (equal weight): Code Quality, Security, Efficiency, Testing, Accessibility, Problem Statement Alignment.

## Stack
Python 3.12 + FastAPI, plain HTML/CSS/JS frontend served by FastAPI (`static/`), Supabase Postgres behind a small `storage` module (`supabase` client, server-side only), numpy cosine similarity in Python for vector search, Gemini API (vision, structured JSON output, function calling), gemini-embedding-2 (image+text).
External services: Gemini API (`GEMINI_API_KEY`, free AI Studio key) and Supabase Postgres (`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, server-side only, never sent to the browser). Hosting: Vercel (Python serverless).
Deployment: Vercel. FastAPI app is `app/main.py` exposing `app` (Vercel auto-detects it; no Dockerfile). `vercel.json` sets `functions: {"app/main.py": {"maxDuration": 60}}`. Static files stay in `static/` served via `StaticFiles` (Vercel promotes them to the CDN). Vercel filesystem is ephemeral and read-only: nothing is written to disk. All config from env vars: `GEMINI_API_KEY`, `GEMINI_MODEL`, `EMBED_MODEL`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, optional `RETENTION_DAYS` (default 30). `.env.example` lists them; real values never committed. Dev: `uvicorn app.main:app` locally against a Supabase project; tests use an in-memory fake storage and mocked Gemini.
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

## Data model (Supabase Postgres; four `lf_` tables already created by the owner; see `docs/schema.md`)
The project is shared with another app: touch only `lf_*` tables, never create or alter tables. RLS on with no policies; server uses `SUPABASE_SERVICE_KEY` only. Tables: `lf_items`, `lf_matches`, `lf_verification_attempts` (questions + expected answers, attempt_no, max 3 then match locks), `lf_notifications`. Every seed row sets `is_sample=true`.
Public item view (pydantic `PublicItem`, used as `response_model` so extra fields cannot leak) = id, kind, status, title, description, category, attributes, location_text, lat, lng, event_time, is_sample, created_at. Never returned: `hidden_details`, `contact_email`, `embedding`, `manage_token_hash`, `image_b64`, `expires_at`.
`storage.py` is the only module that touches Supabase; callers use its small interface so tests can swap in an in-memory fake.

## API
- `GET /healthz`
- `POST /api/items` multipart/JSON (validated, size/type-limited image) -> `{id, manage_token}`; triggers agent.
- `GET /api/items/{id}` public view.
- `GET /api/items/{id}/matches` (token) ranked matches; each kept candidate is upserted into `lf_matches` and carries `match_id`; `cases` lists every stored match (closed ones too).
- `POST /api/matches/{id}/verification/start` (claimant = lost item's token) -> 3 questions (no answers; stored questions are reused, never regenerated).
- `POST /api/matches/{id}/verification/answer` (claimant token) `{answers[3]}` -> `{passed, attempts_left}` only (never echoes expected, no per-question scores). 3 failures lock the match (`rejected`, HTTP 423).
- `GET /api/matches/{id}/handoff` (either party's token; 403 until verified) -> pickup location, other party's contact, handoff code.
- `POST /api/matches/{id}/confirm-return` (finder = found item's token) -> `returned`.
Status flow, enforced in `app/flow.py`: items `reported -> matched -> verified -> returned`, one step at a time; matches `possible|matched -> verified -> returned`, or `-> rejected` (locked).
- `GET /api/items/{id}/notifications` (token).
- `GET /api/items` public list (PublicItem only; used by the UI and the sample demo).
- `GET /api/items/{id}/image` serves the stored JPEG; 404 when there is no photo or it is PII-flagged.
- `DELETE /api/items/{id}` (token) deletes the report and its image (privacy); returns 204, same 404 for wrong/missing-owner token; matches, attempts and notifications cascade. Expired reports are hidden from every read at once and deleted on the next report creation.
Privacy/legal: approximate location only; EXIF stripped from uploads; reports expire after `RETENTION_DAYS` (env, default 30); privacy note on report form; contact details released only in `handoff` after verification; sample-data and not-a-recovery-service disclaimers in UI; `LICENSE` file and short Terms/Privacy section. See CLAUDE.md security rules.
- Rate limit (per IP) on all POSTs; stricter on verify/answer.

## Agent workflow
1. Intake: validate (pydantic), store item, save image.
2. Attribute extraction: Gemini vision + structured JSON schema -> attributes.
3. Embedding: gemini-embedding-2 on image+text -> store vector.
4. Candidate search: load opposite-`kind` items from storage, filter by time window (found after lost, within N days) and distance (haversine), then numpy cosine similarity over the in-memory list. Top 5. (Fine for 12-50 items; faster than a vector DB, easy to test.)
5. Score and explain (Task 5, user-set weights): deterministic score in code (`0.50*embedding + 0.20*location + 0.15*time + 0.15*category`, each 0-1, 0-100 points; `app/scoring.py`), Gemini re-rank via function calling over the top 5 (`app/rerank.py`, tools get_candidate_details / compare_attributes / submit_rerank) blended `min(det, 0.6*det + 0.4*rerank)` (Gemini lowers only), confirmed colour/brand contradictions cap at 54; one capped promotion: code score >= 35, no veto or confirmed contradiction, and rerank >= 85 lifts a pair below 40 to exactly 40 ("possible"), never higher; supervisor (`app/supervisor.py`) returns one decision abstain/twin_alert/high/medium. Hard vetoes: same kind, found before lost, outside 14-day window, beyond 25 km. Status: >=70 `matched` (notify), 40-69 `possible`, <40 dropped. Embedding part: cosine mapped linearly to 0-1 and clamped, 0.55-0.90 when both items have a photo, 0.45-0.80 otherwise. Constants (these ranges, 2 km location scale) are starting guesses tuned by eye on the 12 seed items, not a labelled evaluation.
6. Verification: Gemini generates 3 questions from the found item's hidden details (question text only, expected answers stored server-side).
7. Answer scoring: Gemini compares each answer to expected, returns 0-1; pass if mean >=0.7 and no more than one question below 0.4. Answers with injection phrasing score 0 in code. Cap 3 attempts, then match locked. Fallback if Gemini fails: word overlap. Questions that use a word of the secret (other than words for place or kind of detail) are replaced with generic ones (`app/verify.py`).
8. Notify: write in-app notifications to both parties.
9. Handoff: reveal pickup label + contact code; both sides can mark `returned`.

## Evaluator strategy (from `docs/strategy.md`; its Next.js/Firestore stack parts do NOT apply, our stack is fixed above)
Judging: an automated AI review of repo + live link (seven criteria: problem alignment, code quality, security, efficiency, testing, accessibility, Google services), then a human pitch. The README is the scoring interface. Apply:
- README: live URL + "no login, click Run demo case" note; 2-minute evaluator tour; seven-row criteria -> file/test evidence table; Mermaid architecture + agent flow; "Google services used" and why; matching algorithm with weights and measured results; security/privacy (OWASP LLM mapping); accessibility statement; test commands; setup from `.env.example`; honest limitations.
- Numbers from tested code, never the LLM (score above).
- Measured matching: `python -m tests.eval_matching` over `tests/eval_fixture.json` (18 synthetic cases, Gemini mocked) reports top-1 hit rate, abstention accuracy, twin-alert rate, PII catch rate and false-claim acceptance; results quoted in README. Small and honest, not a claim of general accuracy.
- Owner clues (user-approved addition, Task 4): vision attributes include `owner_clues` (names, roll/ID numbers, stickers, tags written on the item); stored in `attributes` jsonb, never in `PublicItem` (stops fishing). `contains_pii` and `owner_clues` live in `attributes`, no schema change.
- PII-aware photos: Gemini vision attributes include `contains_pii` (ID card, card number, face, address); if true, the public image is withheld (placeholder shown) and the report is flagged.
- Visible agent workflow: "case file" trace panel on the matches page (step, tool called, result summary), announced via `aria-live`.
- Security extras: headers (CSP, frame-ancestors none, nosniff, Referrer-Policy, Permissions-Policy), request size caps, injection-resistance tests (Task 9).
- CI: GitHub Actions running ruff + pytest.
- Demo: sample items seeded at startup; "Run demo case" button walks lost phone -> match -> verification with no login.
- Do not copy rival repos; cite LostNet (PLoS ONE 2024) as prior art in README.

## MVP vs cut
MVP: everything above with in-app notifications, time filter, distance filter, simple clean accessible UI, rate limit, tests, Vercel deploy.
Cut order if behind: 1) email notification (in-app only, already default), 2) frontend polish, 3) distance filter (keep time filter), 4) evaluation harness beyond the tiny seed fixture, multilingual anything. Never cut deploy, tests, verification.
Out of scope: accounts, chat, payments, admin, maps, real email/SMS, multi-language.

## Seed data
12 fake items (6 lost, 6 found, 3 true pairs plus decoys) as `seed/items.json` with tiny images (<20 KB each, labelled sample data). Auto-reseeded at startup when the `items` table is empty.

## Deployment and repo checklist
- [ ] Local: `uvicorn app.main:app` works with `.env` loaded (Supabase + Gemini); `/healthz` OK.
- [ ] Task 11 only: `vercel --prod` (env vars set in Vercel dashboard, never in repo); app is `app/main.py`.
- [ ] Production URL opened in an incognito window works end to end. Known limits: serverless cold starts; rate-limit counters are per-instance (in-memory), so limits are approximate.
- [ ] Repo public, single branch `main`, < 10 MB, `.gitignore` (venv, `.env`, `__pycache__`, creds), no secrets (grep for keys).
- [ ] README: what, architecture, run, test, deploy, assumptions, and a "Google services used" section (Gemini API, gemini-embedding-2).
- [ ] Tests pass (`pytest`), a11y checked by keyboard.
