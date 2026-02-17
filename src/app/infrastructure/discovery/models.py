from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DiscoveryResult:
    ok: bool
    kind: Optional[str]
    base_url: Optional[str]
    config_json: Optional[str]
    suggested_name: Optional[str]
    confidence: float
    evidence: str
    error: Optional[str] = None
