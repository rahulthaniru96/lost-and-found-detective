# Lost & Found Detective

Report a lost or found item in plain language and a photo. Gemini extracts the facts, a deterministic
scorer ranks candidates, and a code-only "Case Supervisor" decides what to do with the result: show a
match, ask a disambiguating question, or admit it isn't sure yet — instead of a model guessing out loud.

**Live:** https://lost-and-found-detective-rose.vercel.app/ — no login, works immediately.
**Repo:** this one. Single branch (`main`).

## 2-minute evaluator tour
1. Open the live URL. The counts on the home page are real (open reports / returned / sample items), not static.
2. **Report a found item** → describe something (e.g. "black umbrella, small tear near the handle"), submit.
3. **Report a lost item** matching it loosely. The matcher returns a confidence band (see below) and, for a
   close pair, a disambiguating question instead of a silent pick.
4. Answer the three Gemini-written ownership questions (generated from hidden details only the reporter gave —
   never from words that would leak the answer). Three wrong attempts locks the match server-side, even on a
   later-correct answer.
5. On success, both sides see the handover code and contact info — never before that.

## How the detective knows what it doesn't know
`app/supervisor.py` is plain, boundary-exact code (no LLM call) that turns a ranked candidate list into exactly
one decision, using only external signals (the deterministic score and the margin to the runner-up — never a
model's opinion of its own confidence):

| Decision | Condition | What the user sees |
|---|---|---|
| `abstain` | top score < 55 | "No confident match yet" |
| `twin_alert` | top ≥ 70 **and** margin to runner-up < 5 | one disambiguating question built from the public attributes that actually differ between the two candidates (`twin_question`, `app/supervisor.py`) |
| `high` | top ≥ 75 and margin ≥ 10 (and Gemini re-check available) | strong match |
| `medium` | everything else above the abstain line | possible match |

If Gemini's re-check is unavailable, a would-be "high" is capped to "medium" and says so — the system never
upgrades its own confidence silently (`app/supervisor.py::decide`).

## Criterion → evidence
| Area | Evidence (file) |
|---|---|
| Structured intake from free text + photo | `app/intake.py`, `app/gemini.py` |
| Deterministic match score (embeddings + attributes + place + time) | `app/scoring.py`, `app/matching.py`, tested in `tests/test_scoring.py` |
| Gemini re-rank, capped — can only demote or weakly promote, never invent a high score | `app/rerank.py`, `tests/test_rerank.py` |
| Confidence bands + twin detection | `app/supervisor.py`, `tests/test_supervisor.py` |
| Ownership verification: hidden-detail questions that provably don't leak the secret, 3-attempt lockout enforced server-side | `app/verify.py`, `tests/test_verify.py` |
| Claim/handoff flow: wrong token, someone else's token and an unknown match id all return the same 404 (no match-id probing) | `app/claims.py` |
| PII-flagged photos are never served publicly | `GET /api/items/{id}/image` returns 404 for flagged items, `app/main.py` |
| Untrusted text (user input and Gemini output alike) stripped of control chars / angle brackets before storage or display | `app/sanitize.py` |
| No inline scripts/handlers, all dynamic text via `textContent`, strict CSP header + meta tag | `static/`, `tests/test_static.py`, `app/main.py` |
| Rate limiting on report-creation and deletion | `app/ratelimit.py` |
| Self-hosted frontend libraries, no CDN (GSAP/ScrollTrigger, Lenis, fonts) — keeps the CSP real | `static/vendor/`, `static/fonts/`, licences in `static/vendor/THIRD_PARTY_LICENSES.txt` |
| Accessible by default: skip link, `aria-live` status updates, full keyboard operability, `prefers-reduced-motion` turns off all decorative motion | `static/app.js`, `static/fx.js` |

## Architecture
FastAPI (Python) on Vercel serverless, Supabase Postgres for storage (RLS on, no client-side policies —
service-role key stays server-side only). Frontend is hand-written HTML/CSS/JS, no framework. Gemini is the
only external AI call: structured intake extraction, photo-based re-rank, and ownership-question generation
and scoring.

## Tests
`pytest` covers scoring, matching, the case supervisor, verification (including that no generated question
leaks its own answer), the claim/handoff flow, seed-data isolation, and static-file safety (no inline
handlers, CSP present). Run locally with the command below. `ruff` is clean.

## Run locally
Copy `.env.example` to `.env`, fill in the values, then `pip install -r requirements-dev.txt`,
`uvicorn app.main:app`, and `pytest`.

## Sample data notice
All items currently in the app besides real test reports are **sample data**: fake items generated for
demonstration. Names, places and contacts are invented. This is a demo, not a real recovery service, and it
does not guarantee that any item is returned.

## Limitations — what breaks first
- The scoring constants in `app/scoring.py` and the confidence-band thresholds in `app/supervisor.py` are
  starting guesses tuned by eye on a handful of sample items, not a labelled evaluation set. No precision/recall
  numbers are claimed because none have been measured yet.
- Twin-alert questions are only as good as the attributes the reporter actually gave; a vague report yields the
  generic fallback question.
- No automated defense against a claimant studying the public listing and guessing hidden details beyond the
  3-attempt lockout; this is a reasonable but not adversarially-tested bound.
- Manually verified in headless Chrome at desktop and phone widths; not yet checked on a real phone, Safari,
  Firefox, or with a screen reader.
- Single language (English) intake and UI.
