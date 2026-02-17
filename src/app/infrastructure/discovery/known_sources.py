from __future__ import annotations

import json
from urllib.parse import urlparse

from app.infrastructure.discovery.models import DiscoveryResult


def resolve_known_source(human_url: str) -> DiscoveryResult | None:
    parsed = urlparse(str(human_url or "").strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").rstrip("/")

    # UHN Careers (JS-rendered) -> SmartRecruiters API source mapping.
    if host == "forms.uhn.ca" and path.lower() == "/uhncareers":
        company_identifier = "UniversityHealthNetwork"
        base_url = f"https://api.smartrecruiters.com/v1/companies/{company_identifier}/postings"
        config = {
            "company_identifier": company_identifier,
            "human_url": human_url,
            "base_url_machine": base_url,
        }
        return DiscoveryResult(
            ok=True,
            kind="SMARTRECRUITERS",
            base_url=base_url,
            config_json=json.dumps(config, ensure_ascii=True, separators=(",", ":")),
            suggested_name="UHN Careers",
            confidence=1.0,
            evidence="Matched known source mapping for forms.uhn.ca/UHNCareers.",
            error=None,
        )

    return None
