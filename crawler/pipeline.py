from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass

import requests

from .config import Config
from .deadline import days_left
from .dedup import dedup_key, find_duplicate
from .models import Job
from .rank import rank_jobs
from .sheet import write_spreadsheet
from .sources import linkedin, pages
from .store import JobStore

logger = logging.getLogger(__name__)


@dataclass
class RunSummary:
    new_jobs: int
    total_jobs: int
    due_alerts: int
    spreadsheet: str


def _deduplicate(jobs: list[Job], store: JobStore, threshold: int) -> list[Job]:
    """Deduplicate within the batch and against stored jobs, keeping one row
    per real-world posting regardless of which site it came from."""
    unique: list[Job] = []
    batch: list[tuple[str, Job]] = []
    stored = store.existing_keys()

    for job in jobs:
        if not job.dedup_key:
            job.dedup_key = dedup_key(job)
        duplicate = find_duplicate(job, batch, threshold) or find_duplicate(job, stored, threshold)
        if duplicate is None:
            unique.append(job)
            batch.append((job.dedup_key, job))
        else:
            duplicate.score = max(duplicate.score, job.score)
            for keyword in job.matched_keywords:
                if keyword not in duplicate.matched_keywords:
                    duplicate.matched_keywords.append(keyword)
            if job.description and len(job.description) > len(duplicate.description):
                duplicate.description = job.description
            if job.deadline and (not duplicate.deadline or job.deadline < duplicate.deadline):
                duplicate.deadline = job.deadline
            if job.company and not duplicate.company:
                duplicate.company = job.company
            if job.location and not duplicate.location:
                duplicate.location = job.location
            duplicate.source = f"{duplicate.source}+{job.source}" if job.source not in duplicate.source else duplicate.source
    return unique


def collect_jobs(config: Config) -> tuple[list[Job], list[Job]]:
    session = requests.Session()
    collected: list[Job] = []
    careers_rows: list[Job] = []

    if config.linkedin_enabled:
        seen_urls: set[str] = set()
        for keyword in config.keywords:
            for location in config.locations:
                logger.info("LinkedIn search: %r in %r", keyword.term, location)
                for job in linkedin.search(
                    session, keyword.term, location,
                    config.max_jobs_per_source, config.request_delay, config.request_timeout,
                ):
                    if job.url in seen_urls:
                        continue
                    seen_urls.add(job.url)
                    collected.append(job)

    for index, page_url in enumerate(config.pages):
        for job in pages.crawl_page(
            session, page_url, f"page:{page_url}",
            config.max_jobs_per_source, config.request_delay, config.request_timeout,
        ):
            collected.append(job)

    for index, careers_url in enumerate(config.careers_pages):
        company, text = pages.collect_career_page(session, careers_url, config.request_timeout)
        if not company:
            continue
        probe = Job(title="", company=company, location="", url=careers_url, source="unsolicited", description=text)
        score, matched = _score_unsolicited(probe, config)
        careers_rows.append(
            Job(
                title=f"Unsolicited application — {company}",
                company=company,
                location="",
                url=careers_url,
                source="unsolicited",
                score=score,
                matched_keywords=matched,
                unsolicited=True,
            )
        )

    for entry in config.manual_entries:
        company = str(entry.get("company", "")).strip()
        if not company:
            continue
        careers_rows.append(
            Job(
                title=f"Unsolicited application — {company}",
                company=company,
                location=str(entry.get("location", "")),
                url=str(entry.get("url", "")),
                source="unsolicited",
                unsolicited=True,
                notes=str(entry.get("notes", "")),
            )
        )

    rank_jobs(collected, config.keywords)
    for row in careers_rows:
        if not row.matched_keywords and not row.notes:
            row.matched_keywords = []
    return collected, careers_rows


def _score_unsolicited(probe: Job, config: Config):
    from .rank import score_job

    probe.title = probe.company
    return score_job(probe, config.keywords)


def run(config: Config, dry_run: bool = False) -> RunSummary:
    collected, careers_rows = collect_jobs(config)
    logger.info("Collected %d job posting(s) from sources", len(collected))

    os.makedirs(os.path.dirname(config.db_path) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(config.spreadsheet) or ".", exist_ok=True)
    store = JobStore(config.db_path)
    try:
        unique = _deduplicate(collected, store, config.similarity_threshold)
        logger.info("%d unique posting(s) after deduplication", len(unique))

        new_count = 0
        for job in unique:
            if store.upsert(job):
                new_count += 1
        for row in careers_rows:
            row.dedup_key = dedup_key(row)
            store.upsert(row)
        first_seen = {
            key: store.conn.execute(
                "SELECT first_seen FROM jobs WHERE dedup_key=?", (key,)
            ).fetchone()[0]
            for key, _ in store.existing_keys()
        }

        all_jobs = store.load_all()
        if not dry_run:
            write_spreadsheet(all_jobs, config.spreadsheet, first_seen)

        due = store.due_alerts(config.days_before_alert)
        if due and not dry_run:
            from .email_alert import send_deadline_alert

            send_deadline_alert(due, config.days_before_alert)
            store.mark_alerted(due)
        elif due:
            logger.info("Dry run: would email %d deadline alert(s)", len(due))

        logger.info(
            "Done: %d new, %d total, %d due alert(s) -> %s",
            new_count, len(all_jobs), len(due), config.spreadsheet,
        )
        return RunSummary(new_count, len(all_jobs), len(due), config.spreadsheet)
    finally:
        store.close()
