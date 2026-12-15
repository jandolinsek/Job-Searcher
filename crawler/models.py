from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Job:
    title: str
    company: str
    location: str
    url: str
    source: str
    description: str = ""
    deadline: date | None = None
    score: float = 0.0
    matched_keywords: list[str] = field(default_factory=list)
    unsolicited: bool = False
    notes: str = ""
    dedup_key: str = ""

    def __post_init__(self) -> None:
        self.title = (self.title or "").strip()
        self.company = (self.company or "").strip()
        self.location = (self.location or "").strip()
