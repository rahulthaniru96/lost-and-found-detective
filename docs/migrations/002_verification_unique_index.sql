-- Applied by hand to the shared Supabase project (as migration "lf_attempts_unique_slot") during Task 7.
-- Makes claiming a verification attempt slot atomic: two concurrent requests cannot both record attempt N.
-- The app maps the resulting unique violation (23505) to a normal 409 / idempotent reuse, never a 500.
-- Safe to re-run.
create unique index if not exists lf_verification_attempts_match_slot_key
  on lf_verification_attempts (match_id, attempt_no);
