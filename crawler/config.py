from __future__ import annotations

import os
from dataclasses import dataclass, field

import yaml


class Keyword:
    __slots__ = ("term", "weight")

    def __init__(self, term: str, weight: float) -> None:
        self.term = str(term).lower()
        self.weight = float(weight)


@dataclass
class Config:
    locations: list[str] = field(default_factory=list)
    keywords: list[Keyword] = field(default_factory=list)
    max_jobs_per_source: int = 40
    similarity_threshold: int = 90
    linkedin_enabled: bool = True
    pages: list[str] = field(default_factory=list)
    careers_pages: list[str] = field(default_factory=list)
    manual_entries: list[dict] = field(default_factory=list)
    days_before_alert: int = 7
    spreadsheet: str = "data/jobs.xlsx"
    db_path: str = "data/jobs.db"
    request_delay: float = 1.5
    request_timeout: int = 20


def load_config(path: str) -> Config:
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    search = raw.get("search") or {}
    dedup = raw.get("dedup") or {}
    sources = raw.get("sources") or {}
    unsolicited = raw.get("unsolicited") or {}
    deadline = raw.get("deadline") or {}
    output = raw.get("output") or {}
    state = raw.get("state") or {}
    crawler = raw.get("crawler") or {}

    keywords = [
        Keyword(entry["term"], entry.get("weight", 1))
        for entry in (search.get("keywords") or [])
        if entry.get("term")
    ]

    return Config(
        locations=[str(loc) for loc in (search.get("locations") or [])],
        keywords=keywords,
        max_jobs_per_source=int(search.get("max_jobs_per_source", 40)),
        similarity_threshold=int(dedup.get("similarity_threshold", 90)),
        linkedin_enabled=bool(sources.get("linkedin", True)),
        pages=[str(p) for p in (sources.get("pages") or [])],
        careers_pages=[str(p) for p in (unsolicited.get("careers_pages") or [])],
        manual_entries=list(unsolicited.get("manual_entries") or []),
        days_before_alert=int(deadline.get("days_before_alert", 7)),
        spreadsheet=str(output.get("spreadsheet", "data/jobs.xlsx")),
        db_path=str(state.get("db", "data/jobs.db")),
        request_delay=float(crawler.get("request_delay_seconds", 1.5)),
        request_timeout=int(crawler.get("request_timeout_seconds", 20)),
    )


def email_settings() -> dict:
    return {
        "host": os.environ.get("SMTP_HOST", ""),
        "port": int(os.environ.get("SMTP_PORT", "587")),
        "user": os.environ.get("SMTP_USER", ""),
        "password": os.environ.get("SMTP_PASSWORD", ""),
        "to": os.environ.get("ALERT_TO", ""),
    }
