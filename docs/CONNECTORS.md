# Connector architecture

## Connector responsibilities
A connector converts a `Source` row into normalized `JobPosting` objects.

### Fetch / Parse / Normalize
- `fetch_list(source) -> dict | str`
- `parse_list(raw, source) -> list[RemotePostingStub]`
- `fetch_detail(source, stub) -> dict | None` (optional)
- `normalize(stub, detail, source) -> JobPosting`

## Source kinds (Phase 3)
- `RSS` (feedparser)
- `SMARTRECRUITERS` (ATS API; requests + JSON)

## Connector selection
- `connector = source.kind.upper()`
- Dispatch:
  - RSS -> rss connector
  - SMARTRECRUITERS -> smartrecruiters connector

## Connector config contract (via sources.config_json)
### Common fields
- `human_url` (optional): the user-facing careers page URL
- `user_agent` (optional override)

### SmartRecruiters-specific fields
- `company_identifier` (required)
- `smarttoken` (optional): API key sent as `X-SmartToken` header
- `query` (optional): pass-through to `q` param
- `limit` (optional): page size, default `100`
- `max_pages` (optional): pagination cap, default `20`

## Normalized output model (JobPosting)
Required fields for DB upsert:
- `job_hash` (stable primary key)
- `source_id`
- `external_id`
- `title`
- `organization`
- `location`
- `posting_date`
- `apply_url`
- `description_text`
- `is_remote`
- `raw_json` (optional; can be stored later if you add a column)

### SmartRecruiters description behavior (current)
- Prefer description content from detail payload (`jobAd.sections` and common description fields).
- If description is missing or clearly placeholder text, fetch posting page URL via `requests` and extract rendered description HTML from:
  - JSON-LD `JobPosting.description` when available
  - common description containers as fallback
- If still unavailable, fallback to posting URL string.
