# SmartRecruiters connector spec (Phase 3)

## Why we need this
Some org pages are JS-rendered (example: `forms.uhn.ca/UHNCareers`). Instead of headless browsing, ingest from SmartRecruiters ATS Posting API.

## Endpoints
Base:
- `GET /v1/companies/{companyIdentifier}/postings` (search/list)
- `GET /v1/companies/{companyIdentifier}/postings/{postingId}` (detail)

The connector should build URLs like:
- `https://api.smartrecruiters.com/v1/companies/{companyIdentifier}/postings?limit=100&offset=0`
- `https://api.smartrecruiters.com/v1/companies/{companyIdentifier}/postings/{postingId}`

## Authentication
Default: unauthenticated (public postings often work).
Optional: if `config_json.smarttoken` exists, include header:
- `X-SmartToken: <token>`

## Pagination
Use `limit` + `offset` until:
- fewer than `limit` items are returned, OR
- offset exceeds reported total, OR
- `max_pages` reached

Defaults:
- limit=100
- max_pages=20

## Mapping to local jobs table
Local columns:
- job_hash (TEXT, unique)
- source_id (INTEGER)
- external_id (TEXT)
- title (TEXT)
- organization (TEXT)
- location (TEXT)
- is_remote (INTEGER)
- is_hybrid (INTEGER)
- posting_date (TEXT)
- first_seen_at (TEXT)
- last_seen_at (TEXT)
- apply_url (TEXT)
- description_text (TEXT)
- keyword_score (REAL)
- keyword_matches_json (TEXT)
- status (TEXT)

### Identity
- external_id = SmartRecruiters posting `id` (string)
- job_hash = sha256("sr|" + company_identifier + "|" + external_id)

### Title / org / dates / URLs
- title = `name`
- organization = `company.name` (fallback to source.name)
- posting_date = `releasedDate` (ISO string)
- apply_url = detail `applyUrl` else detail `postingUrl` else list `ref`
- when `id` is missing from list payload, connector attempts to resolve posting ID from `ref` URL

### Location
Prefer `location.city`, `location.region`, `location.country` / `countryCode`.
Join non-empty with ", ".

### Remote flag
- is_remote = `location.remote` (boolean -> 0/1)

### Description
Description ingestion priority:
1. Detail payload `jobAd.sections` and common description fields.
2. If missing/placeholder, fetch posting URL (`postingUrl`/`ref`/`applyUrl`) with `requests` and parse:
   - JSON-LD `JobPosting.description` (preferred)
   - common job-description containers
3. If still missing, store posting URL string as fallback.

UI behavior in `/jobs/{id}`:
- URL-only `description_text` renders as clickable link.
- HTML `description_text` renders as HTML.
- Plain text renders as plain text.

## DB upsert rules (do not clobber workflow fields)
INSERT (new job):
- set `status='NEW'`
- set `keyword_score=0`
- set `keyword_matches_json='[]'`
- set `first_seen_at=now`, `last_seen_at=now`

UPDATE (existing job):
- update: title, organization, location, is_remote, posting_date, apply_url, description_text, last_seen_at
- DO NOT update: first_seen_at, status, keyword_score, keyword_matches_json

## FTS behavior
Do not write `jobs_fts` directly.
Insert/update `jobs` only; triggers keep `jobs_fts` consistent.

## UI guidance (Sources form)
When `kind=SMARTRECRUITERS`:
- show a hint: “Enter SmartRecruiters company identifier in Config JSON”
- optionally provide a preset config template for UHN:
  - company_identifier = "UniversityHealthNetwork"
  - human_url = "https://forms.uhn.ca/UHNCareers"

## Discovery note
- `/sources` auto-discovery includes a known mapping for:
  - `https://forms.uhn.ca/UHNCareers`
- This allows SmartRecruiters detection without JS execution for that URL.

## Related note
- For Njoyn-specific behavior, discovery, and blocked-source diagnostics, see `docs/NJOYN_XWEB.md`.
- For generic RSS capped-feed fallback behavior and feed coverage diagnostics, see `docs/CONNECTORS.md` and `tests/debug_rss_source.py`.
