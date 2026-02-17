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
- `NJOYN_XWEB` (Njoyn HTML `xweb.asp`; requests + BeautifulSoup)

### RSS coverage behavior (current)
- Base mode reads feed entries directly.
- For RSS-detected sources with `config_json.human_url`, connector can augment capped feeds by crawling paginated human listing pages and extracting job links/details.
- This behavior is generic for any RSS-detected source, not Deloitte-specific.
- Auto-detected RSS sources now include fallback config defaults (`html_fallback`, `rss_min_items`, `max_pages`, `max_detail_fetch`).

## Connector selection
- `connector = source.kind.upper()`
- Dispatch:
  - RSS -> rss connector
  - SMARTRECRUITERS -> smartrecruiters connector
  - NJOYN_XWEB -> njoyn_xweb connector

## Source discovery (Phase 4.1)
The app can detect source configuration from a human URL before saving:
- route: `POST /sources/discover` (preview)
- route: `POST /sources/discover-save` (save detected source)

Current discovery detectors:
- SmartRecruiters detector
- Njoyn XWEB detector
- RSS/Atom detector
- known-source resolver for deterministic mappings (UHN supported)

Discovery UX behavior:
- `POST /sources/discover` always returns page status `200`
- detection failures are shown as inline errors in `/sources`

### Detector module pattern (important)
To avoid monolithic discovery logic, each detector must live in its own file under:
- `src/app/infrastructure/discovery/<detector_name>_detector.py`

Current examples:
- `smartrecruiters_detector.py`
- `njoyn_xweb_detector.py`
- `rss_detector.py`

Each detector should expose one function with this shape:
- `detect_xxx(human_url: str, final_url: str, html: str, ...) -> DiscoveryResult | None`

Rules:
- Return `None` when no confident match.
- Return `DiscoveryResult(ok=True, ...)` only when detector can produce a valid `kind/base_url/config_json`.
- Keep network calls in `source_discovery.py` orchestrator whenever possible, and pass fetched content into detectors.
- Keep detector-specific regexes/parsers inside detector module, not in orchestrator.
- For blocked/challenge responses from upstream sites, connectors should raise explicit actionable errors (not silent zero-output parsing).

### Planned detector modules
- `greenhouse_detector.py`
- `lever_detector.py`
- `workday_detector.py`

Rollout order for each new detector:
1. Add detector module.
2. Wire detector into `source_discovery.py` dispatch order.
3. Add known-source mapping entries in `known_sources.py` only for deterministic exceptions.
4. Update docs (`CONNECTORS.md`, `ARCHITECTURE.md`, `ROADMAP.md`).

## Connector config contract (via sources.config_json)
### Common fields
- `human_url` (optional): the user-facing careers page URL
- `user_agent` (optional override)
- `base_url_machine` (optional): machine endpoint preferred over human page when known
- `request_headers` (optional): short-lived/manual header bridge for blocked sources
- `request_cookies` (optional): short-lived/manual cookie bridge for blocked sources
- `source_notes` (optional): operational notes (allowlisting, escalation context)
- `html_fallback` (optional bool): for RSS sources, allow paginated human-page augmentation
- `rss_min_items` (optional int): RSS count threshold below which HTML fallback triggers

### SmartRecruiters-specific fields
- `company_identifier` (required)
- `smarttoken` (optional): API key sent as `X-SmartToken` header
- `query` (optional): pass-through to `q` param
- `limit` (optional): page size, default `100`
- `max_pages` (optional): pagination cap, default `20`

### Njoyn XWEB-specific fields
- `max_pages` (optional): listing-page fetch cap, default `10`
- `max_detail_fetch` (optional): detail-page fetch cap, default `200`
- `user_agent` (optional): request user-agent override

### Njoyn operational caveat
- Some Njoyn sources are protected by Radware/hCaptcha.
- Browser sessions may succeed while backend plain `requests` calls are redirected/challenged.
- Connector now surfaces explicit errors for:
  - `validate.perfdrive.com` redirect (Radware Bot Manager)
  - unexpected non-Njoyn destination content
  - challenge page markers in response HTML

## Planned access policy model
Reference: `docs/INGESTION_ACCESS_PLAN.md`

Planned `sources.access_mode` values:
- `DIRECT_HTTP`
- `API`
- `BROWSER_ASSISTED`

Planned `sources.access_state` values:
- `READY`
- `BROWSER_ASSISTED_REQUIRED`
- `BACKOFF`

NJOYN planned transition:
- default `DIRECT_HTTP`
- on WAF block: auto-mark `BROWSER_ASSISTED_REQUIRED`
- if machine endpoint found: switch to `API` and ingest from `config_json.base_url_machine`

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
