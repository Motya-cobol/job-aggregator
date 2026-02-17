#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser
import requests


def with_params(url: str, updates: dict[str, str]) -> str:
    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.update(updates)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", urlencode(query), ""))


def summarize_feed(url: str, timeout: int = 30) -> dict:
    parsed = feedparser.parse(url)
    entries = list(getattr(parsed, "entries", []) or [])
    links = list((getattr(parsed, "feed", {}) or {}).get("links") or [])
    next_links = [str(l.get("href") or "") for l in links if str(l.get("rel") or "").lower() == "next"]
    sample = "\n".join(str(e.get("link") or "") for e in entries[:10])
    return {
        "url": url,
        "bozo": bool(parsed.get("bozo")),
        "status": getattr(parsed, "status", None),
        "entries": len(entries),
        "feed_title": (getattr(parsed, "feed", {}) or {}).get("title"),
        "next_links": [n for n in next_links if n],
        "sample_hash": hashlib.sha256(sample.encode("utf-8")).hexdigest()[:12],
    }


def inspect_raw_xml(url: str, timeout: int = 30) -> dict:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    text = response.text or ""

    opensearch = {
        "totalResults": _xml_tag(text, "totalResults"),
        "itemsPerPage": _xml_tag(text, "itemsPerPage"),
        "startIndex": _xml_tag(text, "startIndex"),
    }
    atom_next = re.findall(
        r"<link[^>]+rel=['\"]next['\"][^>]+href=['\"]([^'\"]+)['\"]",
        text,
        flags=re.IGNORECASE,
    )
    return {
        "final_url": str(response.url or url),
        "content_type": str(response.headers.get("content-type") or ""),
        "xml_len": len(text),
        "opensearch": opensearch,
        "atom_next": atom_next,
    }


def _xml_tag(text: str, tag_name: str) -> str:
    m = re.search(rf"<(?:\w+:)?{tag_name}>([^<]+)</(?:\w+:)?{tag_name}>", text, flags=re.IGNORECASE)
    return m.group(1).strip() if m else ""


def crawl_next_pages(start_url: str, max_pages: int = 5) -> dict:
    seen_urls: set[str] = set()
    seen_jobs: set[str] = set()
    page = 0
    url = start_url

    while url and page < max_pages:
        page += 1
        summary = summarize_feed(url)
        seen_urls.add(url)
        parsed = feedparser.parse(url)
        for entry in list(getattr(parsed, "entries", []) or []):
            link = str(entry.get("link") or "").strip()
            if link:
                seen_jobs.add(link)
        next_links = summary["next_links"]
        next_url = ""
        for n in next_links:
            if n and n not in seen_urls:
                next_url = n
                break
        url = next_url

    return {
        "pages_visited": page,
        "unique_job_links": len(seen_jobs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Debug RSS source coverage/pagination.")
    parser.add_argument("--url", required=True, help="RSS URL to inspect.")
    parser.add_argument("--max-pages", type=int, default=5, help="Max pages for rel=next crawl.")
    args = parser.parse_args()

    print("== FEED SUMMARY ==")
    base = summarize_feed(args.url)
    for k, v in base.items():
        print(f"{k}: {v}")

    print("\n== RAW XML ==")
    try:
        raw = inspect_raw_xml(args.url)
        for k, v in raw.items():
            print(f"{k}: {v}")
    except Exception as exc:
        print("raw_xml_error:", exc)

    print("\n== NEXT CRAWL ==")
    try:
        crawl = crawl_next_pages(args.url, max_pages=args.max_pages)
        for k, v in crawl.items():
            print(f"{k}: {v}")
    except Exception as exc:
        print("next_crawl_error:", exc)

    print("\n== URL VARIANTS ==")
    variants = [
        ("limit=100", with_params(args.url, {"limit": "100"})),
        ("count=100", with_params(args.url, {"count": "100"})),
        ("num=100", with_params(args.url, {"num": "100"})),
        ("pagesize=100", with_params(args.url, {"pagesize": "100"})),
        ("start=0", with_params(args.url, {"start": "0"})),
        ("startrow=0", with_params(args.url, {"startrow": "0"})),
    ]
    for label, url in variants:
        try:
            s = summarize_feed(url)
            print(f"{label}: entries={s['entries']} status={s['status']} bozo={s['bozo']} hash={s['sample_hash']}")
        except Exception as exc:
            print(f"{label}: error={exc}")

    print("\nInterpretation:")
    print("- If entries stay at 10 and no next/totalResults hints appear, feed is likely publisher-capped.")
    print("- If rel=next exists, connector can be extended to crawl pages and aggregate more jobs.")
    print("- If variants increase entries, add source-specific config to set that query parameter.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
