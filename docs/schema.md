# Database schema (Supabase Postgres, `public` schema)

The Supabase project is shared with another app. This app only touches tables prefixed `lf_`. Tables were created by the owner, not by this repo: the app never creates or alters tables. RLS is enabled with no policies; only the server (using `SUPABASE_SERVICE_KEY`, never sent to the browser) reads or writes. Column list taken from the PostgREST API description; CHECK constraints and indexes were not inspected.

## lf_items
| column | type | notes |
|---|---|---|
| id | uuid | default `gen_random_uuid()` |
| kind | text | `lost` or `found` |
| status | text | default `reported` |
| title, description | text | required |
| category | text | e.g. wallet, phone |
| attributes | jsonb | required: color, brand, material, distinguishing[] |
| hidden_details | text | server-side only, never returned by any API |
| location_text | text | approximate place label only |
| lat, lng | double precision | approximate |
| event_time | timestamptz | when lost/found, default `now()` |
| contact_email | text | released only after verification |
| image_mime, image_b64 | text | small generated/resized image, EXIF stripped |
| embedding | double precision[] | never returned |
| is_sample | boolean | default false; true for every seed row; labelled "sample data" in the UI |
| manage_token_hash | text | required; SHA-256 of the owner's manage token |
| created_at | timestamptz | default `now()` |
| expires_at | timestamptz | default `now() + 30 days` (retention) |

## lf_matches
id (uuid), lost_item_id, found_item_id (uuid, required), score (integer), reasons (jsonb), state (text, default `possible`), created_at.

## lf_verification_attempts
id (uuid), match_id (uuid), questions (jsonb, required; holds expected answers, server-side only), answers (jsonb), score (numeric), passed (boolean), attempt_no (integer, default 1; max 3 then the match locks), created_at.

Unique index `lf_verification_attempts_match_slot_key` on (match_id, attempt_no) makes claiming an attempt atomic (see `docs/migrations/002_verification_unique_index.sql`).

## lf_notifications
id (uuid), item_id (uuid), message (text), read (boolean, default false), created_at.

## Public item view
Returned by the API: id, kind, status, title, description, category, attributes, location_text, lat, lng, event_time, is_sample, created_at. Never returned: hidden_details, contact_email, embedding, manage_token_hash, image_b64 (image is served by its own endpoint), expires_at.
