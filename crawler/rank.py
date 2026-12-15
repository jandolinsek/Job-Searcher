from __future__ import annotations

import re

from .config import Keyword
from .models import Job

_KEYWORD_CACHE: dict[str, re.Pattern] = {}


def _pattern(term: str) -> re.Pattern:
    compiled = _KEYWORD_CACHE.get(term)
    if compiled is None:
        compiled = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
        _KEYWORD_CACHE[term] = compiled
    return compiled


def score_job(job: Job, keywords: list[Keyword]) -> tuple[float, list[str]]:
    """Rank a job by keyword weights.

    A keyword found in the title counts its full weight; in the description
    half its weight. Each keyword counts at most once.
    """
    title = job.title or ""
    description = job.description or ""
    total = 0.0
    matched: list[str] = []

    for keyword in keywords:
        if _pattern(keyword.term).search(title):
            total += keyword.weight
            matched.append(keyword.term)
        elif description and _pattern(keyword.term).search(description):
            total += keyword.weight * 0.5
            matched.append(keyword.term)

    return total, matched


def rank_jobs(jobs: list[Job], keywords: list[Keyword]) -> None:
    for job in jobs:
        job.score, job.matched_keywords = score_job(job, keywords)
