from __future__ import annotations

from crawler.dedup import dedup_key, find_duplicate, normalize
from crawler.models import Job


def make_job(title: str, company: str = "Acme GmbH") -> Job:
    job = Job(title=title, company=company, location="Vienna", url="https://x", source="test")
    job.dedup_key = dedup_key(job)
    return job


def test_normalize_strips_case_accents_punctuation():
    assert normalize("  D\u00e4ta-Engineer!  ") == "data engineer"


def test_same_posting_from_different_sites_matches():
    a = make_job("Senior Python Developer (m/w/d)", "ACME Incorporated")
    b = make_job("Python Developer, Senior", "Acme")
    candidates = [(a.dedup_key, a)]
    assert find_duplicate(b, candidates, threshold=90) is a


def test_different_jobs_do_not_match():
    a = make_job("Data Engineer")
    b = make_job("Office Manager")
    candidates = [(a.dedup_key, a)]
    assert find_duplicate(b, candidates, threshold=90) is None


def test_short_title_substring_matches():
    a = make_job("Python Developer")
    b = make_job("Developer - Python")
    candidates = [(a.dedup_key, a)]
    assert find_duplicate(b, candidates, threshold=95) is a
