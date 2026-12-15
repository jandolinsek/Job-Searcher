from __future__ import annotations

import sqlite3

from crawler.config import Keyword
from crawler.dedup import dedup_key
from crawler.models import Job
from crawler.pipeline import _deduplicate
from crawler.sheet import write_spreadsheet
from crawler.store import JobStore


def make_store(tmp_path):
    return JobStore(str(tmp_path / "jobs.db"))


def test_deduplicate_merges_same_posting_across_sources(tmp_path):
    store = make_store(tmp_path)
    a = Job(title="Senior Python Developer", company="Acme", location="Vienna", url="https://a/1", source="linkedin")
    b = Job(title="Python Developer (m/w/d) Senior", company="Acme", location="Vienna", url="https://b/2", source="karriere")
    b.description = "longer description with more words about the python role"

    unique = _deduplicate([a, b], store, threshold=90)
    assert len(unique) == 1
    merged = unique[0]
    assert "linkedin" in merged.source and "karriere" in merged.source
    assert merged.description == b.description


def test_store_upsert_dedupes_across_runs(tmp_path):
    store = make_store(tmp_path)
    job = Job(title="Data Engineer", company="Acme", location="Vienna", url="https://a/1", source="linkedin")
    job.dedup_key = dedup_key(job)
    assert store.upsert(job) is True
    assert store.upsert(job) is False
    assert len(store.load_all()) == 1


def test_due_alerts_within_window_only_once(tmp_path):
    store = make_store(tmp_path)
    from datetime import date, timedelta

    soon = date.today() + timedelta(days=5)
    far = date.today() + timedelta(days=40)
    for name, deadline in (("soon", soon), ("far", far)):
        job = Job(title=name, company="Acme", location="", url="https://x", source="t", deadline=deadline)
        job.dedup_key = dedup_key(job)
        store.upsert(job)

    due = store.due_alerts(days_before=7)
    assert [j.title for j in due] == ["soon"]
    store.mark_alerted(due)
    assert store.due_alerts(days_before=7) == []


def test_spreadsheet_written(tmp_path):
    from datetime import date, timedelta

    job = Job(
        title="Python Dev", company="Acme", location="Vienna", url="https://a",
        source="linkedin", score=5.0, matched_keywords=["python"],
        deadline=date.today() + timedelta(days=3),
    )
    path = tmp_path / "out.xlsx"
    write_spreadsheet([job], str(path), {"python acme dev": "2025-01-01T00:00:00"})
    assert path.exists() and path.stat().st_size > 0
