from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

from .models import Job

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower()
    text = _PUNCT_RE.sub(" ", text)
    return _SPACE_RE.sub(" ", text).strip()


STOPWORDS = {"the", "a", "an", "f", "gmbh", "ag", "kg", "gk", "ltd", "llc", "inc"}


def dedup_key(job: Job) -> str:
    """Canonical text for similarity comparison: title + company."""
    tokens = [
        token
        for token in normalize(f"{job.title} {job.company}").split()
        if token not in STOPWORDS
    ]
    return " ".join(sorted(tokens))


def similarity(left: str, right: str) -> float:
    """Token-set ratio: robust to differing token counts between the same
    posting on different sites (company name variants, dropped suffixes)."""
    return fuzz.token_set_ratio(left, right)


def find_duplicate(job: Job, candidates: list[tuple[str, Job]], threshold: int) -> Job | None:
    """Return an existing job whose canonical text is similar enough."""
    key = job.dedup_key
    if not key:
        return None
    best: tuple[float, Job] | None = None
    for candidate_key, candidate in candidates:
        if not candidate_key:
            continue
        score = similarity(key, candidate_key)
        if score >= threshold and (best is None or score > best[0]):
            best = (score, candidate)
    return best[1] if best else None
