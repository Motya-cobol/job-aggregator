# Requirements (updated to support JS-rendered career pages via ATS APIs)

## Core constraints (still true)
- Local-first. No cloud services required to run.
- No LLM-based processing.
- Target: older hardware (low CPU/RAM), stable operation.
- Prefer stable feeds/APIs over brittle scraping.
- Minimal dependencies; no heavy frontend toolchain.

## Clarified source requirement (NEW)
Some career pages are **JavaScript-rendered** (e.g., `forms.uhn.ca/UHNCareers`), meaning raw HTML fetch will not contain job data.
Instead of using headless browsing, the app must support **ATS-backed connectors** that ingest from the ATS API directly.

### Updated rule
- **Allowed:** JS-rendered career pages as a “source”, *only if* we can ingest from a stable upstream endpoint (ATS API).
- **Preferred:** ATS APIs (SmartRecruiters / Greenhouse / Lever / Workday JSON / etc.), then RSS, then static HTML parsing as last resort.
- **Avoid headless by default.** Headless browsing remains an **explicit opt-in** phase later, not required for SmartRecruiters.

## Meaning of `sources.base_url` and `sources.config_json`
- `sources.base_url` should be the **machine-ingest URL** whenever possible (RSS/JSON/ATS endpoint).
- If the user enters a JS-rendered “human URL”, store it as `config_json.human_url` and require enough info to build the API endpoint (e.g., SmartRecruiters `company_identifier`).

## Stability acceptance criteria
- Connector must work with plain `requests` (no browser).
- Connector must tolerate pagination and partial/missing fields.
- Ingestion must never overwrite human workflow fields (`status`, keyword scoring) on updates.
- If a source is blocked by anti-bot controls (challenge/redirect), ingestion must fail with a clear actionable error message rather than silently returning zero parsed jobs.
