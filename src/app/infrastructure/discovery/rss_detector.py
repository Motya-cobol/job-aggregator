from __future__ import annotations

import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.infrastructure.discovery.models import DiscoveryResult


def detect_rss(
    human_url: str,
    final_url: str,
    html: str,
    content_type: str,
) -> DiscoveryResult | None:
    text = html.strip().lower()
    if "application/rss+xml" in content_type or "application/atom+xml" in content_type:
        rss_url = final_url
    elif text.startswith("<?xml") and ("<rss" in text or "<feed" in text):
        rss_url = final_url
    else:
        soup = BeautifulSoup(html, "html.parser")
        link = soup.find("link", attrs={"type": re.compile(r"(rss|atom)\+xml", re.I)})
        href = str(link.get("href") or "").strip() if link else ""
        rss_url = urljoin(final_url, href) if href else ""

    if not rss_url:
        return None

    config = {
        "human_url": human_url,
        # Generic RSS fallback path for capped feeds:
        # augment with paginated human listing when feed output is too small.
        "html_fallback": True,
        "rss_min_items": 25,
        "max_pages": 20,
        "max_detail_fetch": 200,
    }
    return DiscoveryResult(
        ok=True,
        kind="RSS",
        base_url=rss_url,
        config_json=json.dumps(config, ensure_ascii=True, separators=(",", ":")),
        suggested_name="Auto-detected RSS Source",
        confidence=0.8,
        evidence=f"Detected RSS/Atom feed URL: {rss_url}",
        error=None,
    )
