# Njoyn XWEB connector spec

## Scope
Connector kind: `NJOYN_XWEB`

Target pattern:
- `https://clients.njoyn.com/cl3/xweb/xweb.asp?...&page=joblisting...`
- detail pages with `page=jobdetails`

No headless browsing is used. Fetching is done with `requests`, and parsing with `BeautifulSoup`.

## Discovery behavior
Detection matches when all are true:
- host is `clients.njoyn.com` or ends with `.njoyn.com`
- path contains `/xweb/xweb.asp`
- query `page` is `joblisting` or `jobdetails` (case-insensitive)

Discovery normalization:
- force `page=joblisting`
- preserve params (case-insensitive): `clid`, `lang`, `ntkn`, `tbtoken`, `chk`, `wbdisable`
- drop tracking params (`utm_*`, `_ga`, `_gl`, `gclid`, `fbclid`, etc.)
- return:
  - `kind="NJOYN_XWEB"`
  - `base_url=<cleaned listing URL>`
  - `config_json={"human_url":"<original url>"}`

## Connector flow
Interface:
- `fetch_list(source) -> str`
- `parse_list(raw_html, source) -> list[RemotePostingStub]`
- `fetch_detail(source, stub) -> str`
- `normalize(stub, detail_html, source) -> JobPosting`

Runtime wrappers for registry compatibility:
- `fetch(source) -> str`
- `parse(raw, source) -> list[JobPosting]`

## Mapping rules
- `external_id`: Job number field from detail page (fallback to `Jobid` query param)
- canonical hash key: `njoyn|<clid>|<external_id>` (hashed by domain helper)
- `title`: detail page Job title (fallback to listing link text)
- `organization`: `source.name`
- `location`: detail page Location field
- `posting_date`: parse `Date posted` with `%B %d, %Y`; if parsing fails, keep original text
- `apply_url`: detail URL unless a clear Apply link is present
- `description_text`: extracted description/body HTML/text from detail page

Parsing fallback:
- if no `<a href=...jobdetails...>` links are found, extract detail URLs from inline script/onclick/text patterns.
- if no detail URLs are present but numeric job IDs are embedded in script handlers, synthesize detail URLs from the listing URL context.

## Optional `config_json`
- `max_pages` (default `10`)
- `max_detail_fetch` (default `200`)
- `user_agent` (default connector UA string)

`max_detail_fetch` is a hard cap on detail-page requests per run.

## Bot-protection handling
Njoyn endpoints can be protected by Radware/hCaptcha. Browser access can succeed while backend HTTP clients are blocked.

Connector behavior:
- detect `validate.perfdrive.com` redirects and raise:
  - `Blocked by Radware Bot Manager (validate.perfdrive.com redirect)`
- detect unexpected destination content (not Njoyn `xweb.asp`) and raise:
  - `NJOYN source resolved to unexpected destination content`
- detect challenge page HTML markers (`Radware Captcha Page`, `hcaptcha`, etc.) and raise explicit error.
- guards are applied on listing fetch, paginated listing fetches, and detail fetches.

These errors are persisted in source run metadata (`sources.last_error`, `ingestion_runs.error`) and shown in `/sources`.

## Planned access-mode evolution
Reference: `docs/INGESTION_ACCESS_PLAN.md`

- `access_mode` target values:
  - `DIRECT_HTTP`
  - `API`
  - `BROWSER_ASSISTED`
- NJOYN default starts as `DIRECT_HTTP`.
- When WAF blocks are detected, source should be marked `BROWSER_ASSISTED_REQUIRED` (planned `access_state`).
- If machine endpoint is discovered, save to `config_json.base_url_machine` and ingest via `API` mode.
- Optional cookie/session bridge via `config_json.request_headers` and `config_json.request_cookies` is allowed as an intermediate manual workaround.
