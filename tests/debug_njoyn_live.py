#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.infrastructure.connectors import njoyn_xweb
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow
from app.infrastructure.discovery.source_discovery import discover_source_from_url


def build_source(name: str, base_url: str, config_json: str) -> SourceRow:
    return SourceRow(
        id=0,
        name=name,
        kind="NJOYN_XWEB",
        base_url=base_url,
        config_json=config_json,
        enabled=1,
        scan_interval_minutes=360,
        last_success_at=None,
        last_error=None,
        created_at="",
        updated_at="",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Live debug for NJOYN_XWEB connector.")
    parser.add_argument(
        "--url",
        default="https://clients.njoyn.com/cl3/xweb/xweb.asp?CLID=53103&page=joblisting&lang=1",
        help="Human or listing URL to debug.",
    )
    parser.add_argument(
        "--name",
        default="CIHI - Njoyn Careers",
        help="Source name for normalization.",
    )
    parser.add_argument(
        "--max-detail-fetch",
        type=int,
        default=20,
        help="Max detail pages to fetch in full parse debug.",
    )
    args = parser.parse_args()

    human_url = args.url.strip()
    discovery = discover_source_from_url(human_url)
    print("discovery.ok:", discovery.ok)
    print("discovery.kind:", discovery.kind)
    print("discovery.base_url:", discovery.base_url)
    print("discovery.error:", discovery.error)
    print("discovery.evidence:", discovery.evidence)
    print("discovery.config_json:", discovery.config_json)
    print("-" * 80)

    if not discovery.ok or discovery.kind != "NJOYN_XWEB":
        print("Discovery did not resolve to NJOYN_XWEB. Stop.")
        return 2

    config = json.loads(discovery.config_json or "{}")
    config["max_pages"] = 2
    config["max_detail_fetch"] = args.max_detail_fetch
    source = build_source(args.name, str(discovery.base_url), json.dumps(config))

    try:
        raw = njoyn_xweb.fetch_list(source)
    except Exception as exc:
        print("fetch_list failed:", exc)
        return 3

    html_path = Path("/tmp/njoyn_listing_debug.html")
    html_path.write_text(raw, encoding="utf-8")
    print("listing_html.length:", len(raw))
    print("listing_html.saved:", str(html_path))

    stubs = njoyn_xweb.parse_list(raw, source)
    print("parse_list.stub_count:", len(stubs))
    for idx, stub in enumerate(stubs[:10], start=1):
        print(f"stub[{idx}].detail_url:", stub.detail_url)
        print(f"stub[{idx}].title_hint:", stub.title_hint)
        print(f"stub[{idx}].external_id_hint:", stub.external_id_hint)

    if not stubs:
        print("No stubs parsed from listing page. Ingestion will stay at 0 parsed jobs.")
        return 4

    try:
        jobs = njoyn_xweb.parse(raw, source)
    except Exception as exc:
        print("parse failed:", exc)
        return 5

    print("parse.job_count:", len(jobs))
    for idx, job in enumerate(jobs[:10], start=1):
        print(f"job[{idx}].external_id:", job.external_id)
        print(f"job[{idx}].title:", job.title)
        print(f"job[{idx}].location:", job.location)
        print(f"job[{idx}].posting_date:", job.posting_date)
        print(f"job[{idx}].apply_url:", job.apply_url)
        print(f"job[{idx}].canonical_hash_key:", job.canonical_hash_key)
        print(f"job[{idx}].description_len:", len(job.description_text or ''))
        print("-" * 40)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
