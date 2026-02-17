from __future__ import annotations

from dataclasses import dataclass

from app.infrastructure.discovery.source_discovery import DiscoveryResult, discover_source_from_url


@dataclass(frozen=True)
class SourceDiscoveryRequest:
    human_url: str


def discover_source(request: SourceDiscoveryRequest) -> DiscoveryResult:
    return discover_source_from_url(request.human_url)
