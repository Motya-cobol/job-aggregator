# Roadmap (Next Phases)

## Phase 3 (implemented)
Goal achieved: ingest jobs without headless browsing + add jobs UI.

Implemented:
1) Domain models
- `JobPosting` normalized model + deterministic hash helper

2) Connectors (stable-first)
- RSS connector using `feedparser`
- RSS connector generic human-listing augmentation for capped feeds (`human_url` + paginated HTML fallback)
- SmartRecruiters connector using ATS Posting API (`requests`)
- Njoyn XWEB connector using `requests` + BeautifulSoup
- Minimal connector registry (`fetch(source)`, `parse(raw, source)`)

3) Ingestion pipeline
- Create an ingestion run row in `ingestion_runs`
- Fetch → parse → normalize → compute `job_hash` → upsert into `jobs`
- Update `last_seen_at` / `first_seen_at`
- Update `jobs_fts` via triggers automatically

4) UI for jobs
- `GET /jobs` list (filter by q, status, source_id)
- `GET /jobs/{id}` job detail
- Use SQLite FTS: `jobs_fts MATCH ?`
- Job detail description supports:
  - text from connector normalization
  - URL fallback when description text is missing
  - rendered HTML when HTML description is stored

Remaining from Phase 3+:
5) Additional connectors
- JSON API connector (simple `requests` flow)
- ATS-specific adapters (Greenhouse/Lever/Workday)
- HTML fallback parser (requests + BeautifulSoup only)

6) Keyword ruleset (no LLM)
- Store keyword config in `rulesets.ruleset_json`
- Simple scoring: include/exclude lists, weights, location rules

## Phase 4 (application pipeline)
- Pipeline stages (e.g., NONE → SHORTLISTED → APPLIED → INTERVIEW → OFFER/REJECTED)
- UI to move jobs through stages + notes + “export to LaTeX resume” hooks

## Phase 4.1 (implemented baseline)
- Source auto-discovery from human URL in `/sources` UI.
- Implemented detectors:
  - SmartRecruiters
  - Njoyn XWEB
  - RSS/Atom
- Known-source mapping:
  - `https://forms.uhn.ca/UHNCareers` -> SmartRecruiters `UniversityHealthNetwork`
- Discovery can preview and save detected `kind`, `base_url`, and `config_json` without DB migration.
- Discovery errors are user-visible in page without HTTP 400 response.

## Phase 4.2 (next)
- Expand discovery with modular ATS detectors:
  - Greenhouse
  - Lever
  - Workday
- Njoyn HTML connector implemented:
  - `NJOYN_XWEB` connector with detail-page normalization and capped pagination/detail fetch
  - URL-based detector and listing URL normalization for `/xweb/xweb.asp`
  - explicit blocked-source diagnostics for Radware/challenge redirects and content mismatches
- Keep detector-per-file structure in `src/app/infrastructure/discovery/`:
  - no monolithic `source_discovery.py` growth
- Add detector-level fixtures/tests for URL/HTML signatures.
- Keep known mappings in `known_sources.py` only for deterministic fallback cases.

## Known operational constraints
- Some NJOYN sources may block plain HTTP clients while browser sessions still load listings.
- In these cases ingestion is expected to fail with explicit actionable run errors until source/network allowlisting or alternate machine-readable endpoint is available.
- Some RSS feeds are publisher-capped and do not expose pagination metadata; these require fallback augmentation via human listing pages to reach full coverage.

## Planned implementation sequence for blocked sources
Reference: `docs/INGESTION_ACCESS_PLAN.md`

### Phase A (next): structured errors + backoff
- Add DB fields for access policy/state and run diagnostics.
- Persist machine-readable error codes and response metadata for blocked runs.
- Apply exponential backoff to avoid repeated noisy runs.
- Auto-mark blocked NJOYN sources as `BROWSER_ASSISTED_REQUIRED` (planned `access_state`).

### Phase B: machine-endpoint discovery first
- Detect and promote JSON/XHR/vendor API/RSS/XML endpoints.
- Store endpoint in `config_json.base_url_machine`.
- Switch eligible sources from `DIRECT_HTTP` to `API` mode.

### Phase C: optional browser-assisted adapter
- Add opt-in Playwright-based adapter process for high-value blocked sources.
- Keep core app lightweight; adapter is optional and gated per source.
