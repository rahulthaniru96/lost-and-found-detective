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
4. Answer the three ownership questions. Gemini writes them from the finder's private detail; any question that
   repeats a word of that detail is dropped and replaced by a generic one (`app/verify.py`). Three wrong attempts
   lock the match server-side, and a later correct answer is still refused
   (`tests/test_verify.py::test_three_failures_lock_the_match_and_the_fourth_costs_nothing`).
5. On success, both sides see the handover code and contact info — never before that
   (`tests/test_verify.py::test_full_flow_contact_locked_until_pass_and_nothing_secret_leaks`).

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
| Ownership verification: questions that repeat any word of the hidden detail are rejected, 3-attempt lockout enforced server-side | `app/verify.py`, `tests/test_verify.py` |
| Claim/handoff flow: wrong token, someone else's token and an unknown match id all return the same 404 (no match-id probing) | `app/claims.py`, `tests/test_verify.py::test_wrong_missing_and_cross_party_tokens_are_rejected` |
| PII-flagged photos are never served publicly | `GET /api/items/{id}/image` returns 404 for flagged items, `app/main.py`, `tests/test_static.py` |
| Untrusted text (user input and Gemini output alike) stripped of control chars / angle brackets before storage or display | `app/sanitize.py` |
| No inline scripts/handlers, all dynamic text via `textContent`, strict CSP header + meta tag | `static/`, `tests/test_static.py`, `app/main.py` |
| Per-IP rate limiting on every write endpoint, the matches call and verification (answers strictest, 3/min) | `app/ratelimit.py`, limits declared in `app/main.py` |
| Self-hosted frontend libraries, no CDN (GSAP/ScrollTrigger, Lenis, fonts) — keeps the CSP real | `static/vendor/`, `static/fonts/`, licences in `static/vendor/THIRD_PARTY_LICENSES.txt` |
| Accessibility basics: skip link, labelled inputs, `aria-live` status and alert regions, native buttons and links for keyboard use, `prefers-reduced-motion` turns off all decorative motion | `static/app.js`, `static/fx.js` |

## Architecture
FastAPI (Python) on Vercel serverless, Supabase Postgres for storage (RLS on, no client-side policies —
service-role key stays server-side only; see `docs/schema.md`). Frontend is hand-written HTML/CSS/JS, no
framework. Gemini is the only external AI service: structured intake extraction (text and photo,
`app/extract.py`), one text+photo embedding per item (`app/embeddings.py`), a text-only re-rank that never sees
photos, private details or contacts (`app/rerank.py`), and ownership-question generation and scoring
(`app/verify.py`).

## Tests
`pytest` covers scoring, matching, the case supervisor, verification (including that no generated question
leaks its own answer), the claim/handoff flow, seed-data isolation, and static-file safety (no inline
handlers, CSP present). Run locally with the command below. `ruff` is clean.

## Run locally
Copy `.env.example` to `.env`, fill in the values, then `pip install -r requirements-dev.txt`,
`uvicorn app.main:app`, and `pytest`.

## Sample data notice
Items marked **SAMPLE** are fake demo data (created by `app/seed.py`). The footer of every page says the same:
this is a demo, not a real recovery service, and it cannot guarantee that anything is returned
(`static/index.html`, asserted in `tests/test_static.py`).

## Measured, not claimed
Reproduce with `python -m tests.eval_matching` (no network, no keys, deterministic). Fixture: `tests/eval_fixture.json`,
18 synthetic cases, all invented (mock ID cards are marked SPECIMEN): 8 true lost/found pairs, 3 near-identical twin
pairs, 3 lost reports with no true match, 2 PII items, 2 fraudulent claims written only from the public summary.

| Metric | Result | Rate |
|---|---|---|
| Top-1 hit rate (true pairs) | 8/8 | 100% |
| Abstention accuracy (no true match) | 3/3 | 100% |
| Twin-alert rate (near-identical pairs) | 3/3 | 100% |
| PII catch rate (photo + match view withheld) | 2/2 | 100% |
| False-claim acceptance (lower is better) | 0/2 | 0% |
| Control: owner stating the hidden detail accepted | 2/2 | 100% |

How to read this honestly:
- Gemini is mocked. Re-rank and answer grading are switched off, so the code-only fallbacks run (as when Gemini is
  down), and embeddings are a word-hash stand-in. It measures the real search, scoring, supervisor, PII handling
  and verification code, not Gemini's embedding or grading quality.
- The fixture is small and was written by us; lost and found descriptions share most of their wording, so 100%
  here is a regression check of the logic, not an accuracy claim. Without the re-rank, strong pairs are reported as
  "medium" (the supervisor caps code-only confidence), which is by design.
- PII "catch" assumes the vision step flagged the item (the mock returns the fixture's flag); what is measured is
  that a flagged item's photo is never served and its match card shows only a placeholder.
- Fraud claims are graded by the word-overlap fallback against the hidden detail; the control row shows the same
  grader accepts an owner who states that detail.

## Design decisions — what we deliberately did not build

Each of these is a choice with a reason, not an oversight.

**No accounts or login.** Ownership is proved by knowledge, not identity. Each report is tied to a manage
token held in the reporter's browser (`manage_token_hash`, `app/claims.py`), and a wrong token, the other
party's token and an unknown match id all return the same 404, so match ids cannot be probed. A signup step
is friction at the moment someone is deciding whether to bother reporting at all. The tradeoff, stated plainly: clearing browser storage loses the ability to manage your own report.

**No confidence percentage shown to the user.** The supervisor works in integer points and the UI shows only a
band — high, medium, twin alert, abstain (`app/supervisor.py`, `static/app.js`). The points and their breakdown
stay in the matches API response for transparency, but the page never renders them as a number. A percentage implies a precision
these thresholds have not earned, and a model's opinion of its own confidence is not used as a signal at all.

**Contact details are never shown before verification passes.** There is no "message the finder" path that
bypasses the ownership check, because that path is the one a fisherman would use.

**Free-text area instead of map coordinates.** The "where" field asks for an area or building, not a full
address, and the page never asks for the device's location (the API accepts optional coordinates, but the
form does not send them). Precise coordinates of where a person lost a wallet are exactly
what a public board should not hold.

**Photos: 15 MB rejected client-side, resized to 1024 px, capped at 2 MB server-side.** Re-encoding strips
EXIF and GPS as a side effect, and a decompression-bomb guard is in place (`app/intake.py`). Items flagged
as showing personal data never have a photo served at all: `GET /api/items/{id}/image` returns 404 and the
card shows a routed-to-office notice instead.

**No vector database.** Cosine similarity is computed in code over stored vectors. At this scale that is
equivalent to an index, and it avoids infrastructure that would not change a single result.

**No framework and no CDN.** Plain HTML/CSS/JS, with GSAP, Lenis and the fonts vendored into
`static/vendor/` and `static/fonts/`. A strict Content-Security-Policy is only meaningful if nothing loads
from a third-party origin, and there is no build step to fail on a serverless deploy.

**No multilingual intake.** Competing on breadth was a deliberate pass; that effort went into the decision
layer instead.

**No admin review queue.** Rather than escalating uncertainty to a human who does not exist in a demo, the
supervisor abstains or asks one disambiguating question. The system declines to guess rather than deferring
the guess.

**No email or SMS notifications.** Notifications are in-app. External delivery needs provider credentials,
deliverability handling and a spam surface, and contact exchange already happens in-app once verification
passes.

**No CAPTCHA.** Abuse is bounded by per-IP rate limits on every write endpoint and on verification
(`app/ratelimit.py`, limits in `app/main.py`).
CAPTCHAs add friction to a flow that already suffers from it, and they are a known accessibility problem.

**No install-as-app (PWA).** A service worker's caching layer is a real risk against a strict CSP and a live
deployment, for a tool used in short bursts rather than daily.

**Not built, and what we would build next, in order:** a blind photo re-check (extract attributes from the
photo alone, compare field by field against the written report, surface contradictions); owner-discovery
clues (names, roll numbers or asset tags visible on the item); then a retention-clock badge over the existing 30-day policy.

## Limitations — what breaks first
- The scoring constants in `app/scoring.py` and the confidence-band thresholds in `app/supervisor.py` are
  starting guesses tuned by eye on a handful of sample items, not a labelled evaluation set. The only measured numbers are
  the small synthetic fixture above.
- Twin-alert questions are only as good as the attributes the reporter actually gave; a vague report yields the
  generic fallback question.
- No automated defense against a claimant studying the public listing and guessing hidden details beyond the
  3-attempt lockout; this is a reasonable but not adversarially-tested bound.
- Manually verified in headless Chrome at desktop and phone widths; not yet checked on a real phone, Safari,
  Firefox, or with a screen reader.
- Single language (English) intake and UI.
