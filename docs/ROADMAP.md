# Roadmap (Next Phases)

## Phase 3 (implemented)
Goal achieved: ingest jobs without headless browsing + add jobs UI.

Implemented:
1) Domain models
- `JobPosting` normalized model + deterministic hash helper

2) Connectors (stable-first)
- RSS connector using `feedparser`
- SmartRecruiters connector using ATS Posting API (`requests`)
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
