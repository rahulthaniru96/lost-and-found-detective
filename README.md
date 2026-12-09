# Lost and Found Detective

AI-powered Lost & Found matcher (PromptWars PS01). Work in progress: the full README (evaluator tour, criteria-to-evidence table, architecture, Google services used) is written in Task 10.

## Sample data notice
All items currently in the app are **sample data**: 12 fake items generated for demonstration, with generated placeholder images (not photos of real objects). Names, places and contacts are invented. This is a demo, not a real recovery service, and it does not guarantee that any item is returned.

## Matching constants (starting guesses)
The embedding part of the match score maps cosine similarity linearly to 0-1 and clamps it: 0.55-0.90 when both items have a photo, 0.45-0.80 when one side has no photo (`app/scoring.py`). These values are starting guesses tuned by eye on the 12 sample items, not a labelled evaluation. Gemini's re-rank can lower a score; its only upward effect is a capped promotion of a weak but plausible pair (code score at least 35, no veto, Gemini at least 85) to "possible", never higher (`app/rerank.py`, tested in `tests/test_rerank.py`).

## Run locally
Copy `.env.example` to `.env`, fill in the values, then `pip install -r requirements-dev.txt`, `uvicorn app.main:app`, and `pytest`.
