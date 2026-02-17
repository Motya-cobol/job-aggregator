from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

import requests

from app.infrastructure.discovery.models import DiscoveryResult
from app.infrastructure.discovery.known_sources import resolve_known_source
from app.infrastructure.discovery.njoyn_xweb_detector import detect_njoyn_xweb
from app.infrastructure.discovery.rss_detector import detect_rss
from app.infrastructure.discovery.smartrecruiters_detector import detect_smartrecruiters


def discover_source_from_url(human_url: str) -> DiscoveryResult:
    url = str(human_url or "").strip()
    if not url:
        return DiscoveryResult(
            ok=False,
            kind=None,
            base_url=None,
            config_json=None,
            suggested_name=None,
            confidence=0.0,
            evidence="",
            error="URL is required.",
        )
    if not _is_safe_public_url(url):
        return DiscoveryResult(
            ok=False,
            kind=None,
            base_url=None,
            config_json=None,
            suggested_name=None,
            confidence=0.0,
            evidence="",
            error="URL must be a public http(s) URL.",
        )

    known = resolve_known_source(url)
    if known is not None:
        return known

    njoyn = detect_njoyn_xweb(human_url=url, final_url=url)
    if njoyn is not None:
        return njoyn

    headers = {"User-Agent": "LocalJobAggregator/phase4-discovery"}
    try:
        response = requests.get(url, headers=headers, timeout=20)
        response.raise_for_status()
    except requests.RequestException as exc:
        return DiscoveryResult(
            ok=False,
            kind=None,
            base_url=None,
            config_json=None,
            suggested_name=None,
            confidence=0.0,
            evidence="",
            error=f"Could not fetch URL: {exc}",
        )

    final_url = str(response.url or url)
    html = response.text or ""
    content_type = str(response.headers.get("content-type") or "").lower()

    smartrecruiters = detect_smartrecruiters(human_url=url, final_url=final_url, html=html)
    if smartrecruiters is not None:
        return smartrecruiters

    rss = detect_rss(human_url=url, final_url=final_url, html=html, content_type=content_type)
    if rss is not None:
        return rss

    return DiscoveryResult(
        ok=False,
        kind=None,
        base_url=None,
        config_json=None,
        suggested_name=None,
        confidence=0.0,
        evidence="No known source signature matched.",
        error="Could not auto-detect connector for this URL.",
    )


def _is_safe_public_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True
