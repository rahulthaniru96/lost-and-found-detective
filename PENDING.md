# PENDING (known limitations and unverified items; kept current, finalized in Task 11)

- Seeding is not race-proof: two serverless cold starts at the same moment could both see no sample rows and insert 12 each. Tables cannot be altered (shared project), so no unique constraint. Mitigation if it happens: delete duplicate `is_sample` rows by hand.
- Seed rows have no embeddings yet (Task 4 backfills).
- Gemini function calling is not yet exercised against the chosen model (`gemini-3.8-flash`); only JSON mode and embedding were checked.
- CHECK constraints and indexes of the `lf_` tables were not inspected (allowed `status`/`state` values unverified).
- Vercel deploy not yet done or tested.
- Rate-limit counters will be per serverless instance (approximate) once added in Task 3.
- Nothing pushed to GitHub: the push was blocked by the permission prompt; the user must push or approve it.
