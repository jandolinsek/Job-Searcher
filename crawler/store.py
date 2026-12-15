from __future__ import annotations

import sqlite3
from datetime import date, datetime

from .dedup import dedup_key
from .models import Job

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_key TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT NOT NULL,
    url TEXT NOT NULL,
    source TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    deadline TEXT,
    score REAL NOT NULL DEFAULT 0,
    matched_keywords TEXT NOT NULL DEFAULT '',
    unsolicited INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    alerted_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_dedup ON jobs (dedup_key);
"""


class JobStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def existing_keys(self) -> list[tuple[str, Job]]:
        rows = self.conn.execute(
            "SELECT dedup_key, title, company, location, url, source, description, "
            "score, matched_keywords, unsolicited, notes, deadline FROM jobs"
        ).fetchall()
        return [(row[0], self._row_to_job(row)) for row in rows]

    @staticmethod
    def _row_to_job(row: tuple) -> Job:
        job = Job(
            title=row[1], company=row[2], location=row[3], url=row[4], source=row[5],
            description=row[6], score=row[7],
            matched_keywords=[k for k in row[8].split(",") if k],
            unsolicited=bool(row[9]), notes=row[10],
        )
        job.dedup_key = row[0]
        if row[11]:
            job.deadline = date.fromisoformat(row[11])
        return job

    def load_all(self) -> list[Job]:
        return [job for _, job in self.existing_keys()]

    def upsert(self, job: Job, merge_alternate_url: str | None = None) -> bool:
        """Insert a new job or refresh an existing duplicate.

        Returns True when a new row was created. On refresh, keeps the best
        (longest) description, highest score, earliest deadline and newest
        first_seen.
        """
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        key = job.dedup_key or dedup_key(job)
        row = self.conn.execute(
            "SELECT id, description, score, matched_keywords, deadline, first_seen "
            "FROM jobs WHERE dedup_key = ?",
            (key,),
        ).fetchone()
        if row is None:
            self.conn.execute(
                "INSERT INTO jobs (dedup_key, title, company, location, url, source, "
                "description, deadline, score, matched_keywords, unsolicited, notes, "
                "first_seen, last_seen) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key, job.title, job.company, job.location, job.url, job.source,
                    job.description,
                    job.deadline.isoformat() if job.deadline else None,
                    job.score, ",".join(job.matched_keywords), int(job.unsolicited),
                    job.notes, now, now,
                ),
            )
            self.conn.commit()
            return True

        job_id, old_desc, old_score, old_keywords, old_deadline, first_seen = row
        description = job.description if len(job.description) > len(old_desc or "") else old_desc
        score = max(job.score, old_score or 0.0)
        keywords = job.matched_keywords or [k for k in (old_keywords or "").split(",") if k]
        deadline = min(
            (d for d in (job.deadline, date.fromisoformat(old_deadline) if old_deadline else None) if d),
            default=None,
        )
        self.conn.execute(
            "UPDATE jobs SET title=?, company=?, location=?, description=?, score=?, "
            "matched_keywords=?, deadline=?, last_seen=?, url=? WHERE id=?",
            (
                job.title, job.company, job.location or self._location(job_id), description,
                score, ",".join(keywords),
                deadline.isoformat() if deadline else None, now,
                merge_alternate_url or job.url, job_id,
            ),
        )
        self.conn.commit()
        return False

    def _location(self, job_id: int) -> str:
        row = self.conn.execute("SELECT location FROM jobs WHERE id=?", (job_id,)).fetchone()
        return row[0] if row else ""

    def due_alerts(self, days_before: int) -> list[Job]:
        cutoff = date.today().toordinal() + days_before
        due: list[Job] = []
        for job in self.load_all():
            if job.deadline is None or job.unsolicited:
                continue
            if job.deadline.toordinal() <= cutoff and job.deadline >= date.today():
                row = self.conn.execute(
                    "SELECT alerted_at FROM jobs WHERE dedup_key=?", (job.dedup_key,)
                ).fetchone()
                if row and row[0]:
                    continue
                due.append(job)
        return due

    def mark_alerted(self, jobs: list[Job]) -> None:
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        for job in jobs:
            self.conn.execute(
                "UPDATE jobs SET alerted_at=? WHERE dedup_key=?", (now, job.dedup_key)
            )
        self.conn.commit()
