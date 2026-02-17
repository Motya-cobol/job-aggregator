# Ingestion Access Plan (WAF/Anti-Bot Resilience)

## Why this exists
Some sources (notably some Njoyn endpoints) can serve jobs to normal browsers but block plain HTTP clients (`requests`, `curl`) through challenge redirects and bot checks.

This plan defines the exact DB/config changes and phased implementation to handle that safely and predictably.

Note:
- Current code already includes generic RSS capped-feed augmentation using `human_url` pagination fallback.
- The plan below remains future-facing for access policy/state, structured diagnostics, and optional browser-assisted operation.

## Target model
- Keep default ingestion lightweight and local-first.
- Prefer machine endpoints (API/RSS/XML/JSON) over browser-page scraping.
- Treat browser-assisted fetch as optional and explicitly enabled per source.

## DB changes (exact draft)

### 1) `sources` table
Add access policy/state fields:

```sql
ALTER TABLE sources ADD COLUMN access_mode TEXT NOT NULL DEFAULT 'DIRECT_HTTP'
  CHECK (access_mode IN ('DIRECT_HTTP','API','BROWSER_ASSISTED'));

ALTER TABLE sources ADD COLUMN access_state TEXT NOT NULL DEFAULT 'READY'
  CHECK (access_state IN ('READY','BROWSER_ASSISTED_REQUIRED','BACKOFF'));

ALTER TABLE sources ADD COLUMN backoff_until TEXT NULL;
ALTER TABLE sources ADD COLUMN backoff_attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE sources ADD COLUMN source_notes TEXT NULL;
```

Semantics:
- `access_mode`:
  - `DIRECT_HTTP` - current connector fetch behavior.
  - `API` - ingest from machine endpoint (preferred once discovered).
  - `BROWSER_ASSISTED` - optional browser-assisted adapter path.
- `access_state`:
  - `READY` - normal runs allowed.
  - `BROWSER_ASSISTED_REQUIRED` - connector is blocked by WAF/challenge on current network/profile.
  - `BACKOFF` - temporary cooldown to avoid noisy repeated failures.

### 2) `ingestion_runs` table
Add structured diagnostics:

```sql
ALTER TABLE ingestion_runs ADD COLUMN error_code TEXT NULL;
ALTER TABLE ingestion_runs ADD COLUMN final_url TEXT NULL;
ALTER TABLE ingestion_runs ADD COLUMN response_content_type TEXT NULL;
ALTER TABLE ingestion_runs ADD COLUMN response_sample_hash TEXT NULL;
ALTER TABLE ingestion_runs ADD COLUMN response_sample_text TEXT NULL;
ALTER TABLE ingestion_runs ADD COLUMN blocked_by_waf INTEGER NOT NULL DEFAULT 0;
```

Conventions:
- `error_code` values (initial set):
  - `WAF_REDIRECT`
  - `CAPTCHA_PAGE`
  - `UNEXPECTED_DESTINATION`
  - `FETCH_TIMEOUT`
  - `HTTP_ERROR`
  - `PARSE_ERROR`
- `response_sample_text`: first `N` chars (recommend `N=512`) after basic whitespace normalize.
- `response_sample_hash`: `sha256(response_sample_text)`.

## Config JSON changes (exact draft)
Use/extend `sources.config_json`:

- `base_url_machine` (string, optional): machine-ingest endpoint (API/feed/XML/JSON).
- `human_url` (string, optional): human-facing careers URL.
- `request_headers` (object, optional): connector-specific header overrides.
- `request_cookies` (object, optional): short-lived cookie bridge for manual unblock.
- `browser_assisted` (object, optional):
  - `enabled` (bool)
  - `adapter` (string; e.g., `playwright_local`)
  - `profile` (string; local browser profile/tag)
- `source_notes` (string, optional): operational notes, including allowlisting status.

NJOYN guidance:
- start with `access_mode='DIRECT_HTTP'`.
- when blocked by WAF/challenge, set `access_state='BROWSER_ASSISTED_REQUIRED'`.
- when machine endpoint discovered, set `access_mode='API'` and `config_json.base_url_machine`.

## Phase plan

## Phase A: Structured errors + backoff
Goal: stop silent/ambiguous failures and reduce repeated noisy blocked runs.

Deliverables:
1. Implement DB migrations above (`sources`, `ingestion_runs`).
2. Add typed fetch/ingestion exceptions with error codes + metadata.
3. Persist run diagnostics:
   - `error_code`, `final_url`, `response_content_type`, sample hash/text, `blocked_by_waf`.
4. Backoff policy:
   - on `WAF_REDIRECT`/`CAPTCHA_PAGE`/`UNEXPECTED_DESTINATION`:
     - `backoff_attempts += 1`
     - exponential cooldown (e.g., 5m, 15m, 60m, 6h; capped)
     - set `access_state='BACKOFF'`
5. UI updates in `/sources`:
   - show `access_mode`, `access_state`, `backoff_until`, `last error_code`.
6. NJOYN:
   - auto-mark `access_state='BROWSER_ASSISTED_REQUIRED'` when blocked.

Acceptance criteria:
- blocked source runs show explicit structured cause and cooldown.
- no silent `parsed_count=0` ambiguity for blocked pages.

## Phase B: Machine-endpoint discovery first
Goal: replace brittle page scraping with stable machine URLs whenever available.

Deliverables:
1. Add discovery probes for blocked sources:
   - JSON/XHR endpoint hints from HTML/script text.
   - vendor API signatures.
   - RSS/XML feed links.
2. Extend `source_discovery` result with optional machine endpoint recommendation.
3. On confident machine endpoint:
   - set `access_mode='API'`
   - save `config_json.base_url_machine`
   - update source base URL policy in UI (display both human + machine URLs).
4. Add detector tests/fixtures for machine-endpoint extraction.

Acceptance criteria:
- blocked human pages can still ingest via discovered machine endpoint when available.

## Phase C: Optional browser-assisted adapter
Goal: provide controlled fallback for high-value blocked sources.

Deliverables:
1. Build separate optional adapter process (Playwright):
   - handles real-browser challenge/session flow.
   - returns post-challenge HTML/JSON payload to connector.
2. Gate by source and feature flag:
   - only when `access_mode='BROWSER_ASSISTED'` and adapter enabled.
3. Keep core app lightweight:
   - adapter is optional dependency/service, not required for baseline setup.
4. Add safety/logging:
   - strict timeout limits
   - explicit opt-in auditing in source notes.

Acceptance criteria:
- blocked sources can ingest through adapter when explicitly enabled.
- baseline local-first setup still works without headless/browser packages.

## Operational policy
- For high-priority sources, request IP/user-agent allowlisting from site owner.
- Record allowlisting status and contact notes in source notes.
- Prefer `API` mode even after allowlisting if stable machine endpoint exists.
