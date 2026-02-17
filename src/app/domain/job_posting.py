from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Optional


@dataclass(frozen=True)
class JobPosting:
    external_id: Optional[str]
    title: str
    organization: str
    location: str
    is_remote: bool
    is_hybrid: bool
    posting_date: Optional[str]
    apply_url: str
    description_text: str
    canonical_hash_key: Optional[str] = None


def _norm(value: str) -> str:
    return " ".join(value.strip().split())


def compute_job_hash(source_id: int, job: JobPosting) -> str:
    if job.canonical_hash_key:
        return sha256(job.canonical_hash_key.encode("utf-8")).hexdigest()

    stable_id = job.external_id or job.apply_url or job.title
    payload = "|".join(
        [
            str(source_id),
            _norm(stable_id).lower(),
            _norm(job.title).lower(),
            _norm(job.organization).lower(),
        ]
    )
    return sha256(payload.encode("utf-8")).hexdigest()
