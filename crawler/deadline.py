from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta

from dateutil import parser as date_parser

_DEADLINE_WORDS = (
    r"application\s+deadline|deadline|apply\s+by|apply\s+until|"
    r"applications\s+by|applications\s+close|closing\s+date|"
    r"bewerbungsfrist|bewerbung\s+bis|frist"
)
_DEADLINE_RE = re.compile(_DEADLINE_WORDS, re.IGNORECASE)
_CONTEXT_WINDOW = 200

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
    "j\u00e4nner": 1, "j\u00e4n": 1, "februar": 2, "m\u00e4rz": 3, "mai": 5,
    "juni": 6, "juli": 7, "oktober": 10, "dezember": 12,
    "mrz": 3, "okt": 10, "dez": 12,
}
_MONTH_RE = r"(?:jan(?:uary|\u00e4r|uar)?|feb(?:ruary|ruar)?|mar(?:ch)?|m\u00e4r(?:z)?|apr(?:il)?|may|mai|june?|juni?|july?|juli?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|okt(?:ober)?|nov(?:ember)?|dec(?:ember)?|dez(?:ember)?)"

_DATE_PATTERNS = [
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
    re.compile(r"\b(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{2,4})\b"),
    re.compile(r"\b(\d{1,2})\.?\s+(" + _MONTH_RE + r")\.?\s+(\d{4})\b", re.IGNORECASE),
    re.compile(r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.IGNORECASE),
    re.compile(r"\b(\d{1,2})\.?\s+(" + _MONTH_RE + r")\b", re.IGNORECASE),
]


def _month_number(name: str) -> int | None:
    return _MONTHS.get(name.strip().lower().rstrip("."))


def _as_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _dates_in(text: str) -> list[date]:
    today = date.today()
    found: list[date] = []

    for match in _DATE_PATTERNS[0].finditer(text):
        parsed = _as_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if parsed:
            found.append(parsed)

    for match in _DATE_PATTERNS[1].finditer(text):
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if year < 100:
            year += 2000
        parsed = _as_date(year, month, day)
        if parsed:
            found.append(parsed)

    for match in _DATE_PATTERNS[2].finditer(text):
        day, month = int(match.group(1)), _month_number(match.group(2))
        if month:
            parsed = _as_date(int(match.group(3)), month, day)
            if parsed:
                found.append(parsed)

    for match in _DATE_PATTERNS[3].finditer(text):
        month = _month_number(match.group(1))
        if month:
            parsed = _as_date(int(match.group(3)), month, int(match.group(2)))
            if parsed:
                found.append(parsed)

    for match in _DATE_PATTERNS[4].finditer(text):
        month = _month_number(match.group(2))
        if month:
            day = int(match.group(1))
            for year in (today.year, today.year + 1):
                parsed = _as_date(year, month, day)
                if parsed and parsed >= today - timedelta(days=1):
                    found.append(parsed)
                    break

    return found


def parse_date_string(text: str) -> date | None:
    try:
        parsed = date_parser.parse(text.strip(), dayfirst=True, fuzzy=True)
        return parsed.date()
    except (ValueError, OverflowError):
        return None


def extract_deadline(text: str) -> date | None:
    """Best-effort deadline extraction from free text.

    Looks for date-like tokens near deadline vocabulary; falls back to
    dateutil's fuzzy parser on those snippets only.
    """
    if not text:
        return None

    normalized = unicodedata.normalize("NFKC", text)
    for match in _DEADLINE_RE.finditer(normalized):
        start = max(0, match.start() - 30)
        end = min(len(normalized), match.end() + _CONTEXT_WINDOW)
        snippet = normalized[start:end]
        for candidate in _dates_in(snippet):
            return candidate
        parsed = parse_date_string(snippet.split("\n")[0][:80])
        if parsed and parsed >= date.today() - timedelta(days=1):
            return parsed
    return None


def days_left(deadline: date | None, today: date | None = None) -> int | None:
    if deadline is None:
        return None
    return (deadline - (today or date.today())).days
