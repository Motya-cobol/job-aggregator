from __future__ import annotations

import json
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.infrastructure.discovery.models import DiscoveryResult

TRACKING_KEYS = {
    "_ga",
    "_gl",
    "fbclid",
    "gclid",
    "msclkid",
    "mc_cid",
    "mc_eid",
}
PRESERVED_KEYS = {"clid", "lang", "ntkn", "tbtoken", "chk", "wbdisable"}


def detect_njoyn_xweb(human_url: str, final_url: str) -> DiscoveryResult | None:
    candidate = str(final_url or human_url or "").strip()
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    if not (_is_njoyn_host(host) and "/xweb/xweb.asp" in path):
        return None

    query_map = {k.lower(): v for k, v in parse_qsl(parsed.query, keep_blank_values=True)}
    page_value = str(query_map.get("page") or "").lower()
    if page_value not in {"joblisting", "jobdetails"}:
        return None

    cleaned = _clean_listing_url(candidate)
    config = {"human_url": human_url}
    return DiscoveryResult(
        ok=True,
        kind="NJOYN_XWEB",
        base_url=cleaned,
        config_json=json.dumps(config, ensure_ascii=True, separators=(",", ":")),
        suggested_name="Njoyn Careers",
        confidence=0.95,
        evidence="Detected Njoyn xweb.asp URL pattern and normalized listing URL.",
        error=None,
    )


def _is_njoyn_host(host: str) -> bool:
    return host.endswith(".njoyn.com") or "clients.njoyn.com" in host


def _clean_listing_url(url: str) -> str:
    parsed = urlparse(url)
    preserved: list[tuple[str, str]] = []
    seen: set[str] = set()
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        key_l = key.lower()
        if key_l in seen:
            continue
        if _is_tracking_key(key_l):
            continue
        if key_l in PRESERVED_KEYS:
            seen.add(key_l)
            preserved.append((key, value))

    query = [("page", "joblisting")] + preserved
    return urlunparse(
        (
            parsed.scheme or "https",
            parsed.netloc,
            parsed.path,
            "",
            urlencode(query),
            "",
        )
    )


def _is_tracking_key(key: str) -> bool:
    return key in TRACKING_KEYS or key.startswith("utm_")
