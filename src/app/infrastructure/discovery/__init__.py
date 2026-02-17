from app.infrastructure.discovery.models import DiscoveryResult
from app.infrastructure.discovery.njoyn_xweb_detector import detect_njoyn_xweb
from app.infrastructure.discovery.rss_detector import detect_rss
from app.infrastructure.discovery.smartrecruiters_detector import detect_smartrecruiters
from app.infrastructure.discovery.source_discovery import discover_source_from_url

__all__ = [
    "DiscoveryResult",
    "discover_source_from_url",
    "detect_smartrecruiters",
    "detect_njoyn_xweb",
    "detect_rss",
]
