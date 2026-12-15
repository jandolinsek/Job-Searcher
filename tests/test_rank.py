from __future__ import annotations

from crawler.config import Keyword
from crawler.models import Job
from crawler.rank import score_job


def make_job(title: str, description: str = "") -> Job:
    return Job(title=title, company="Acme", location="Vienna", url="https://x/y", source="test", description=description)


KEYWORDS = [
    Keyword("python", 5),
    Keyword("machine learning", 4),
    Keyword("backend", 2),
]


def test_title_match_counts_full_weight():
    score, matched = score_job(make_job("Senior Python Backend Developer"), KEYWORDS)
    assert score == 7.0
    assert set(matched) == {"python", "backend"}


def test_description_match_counts_half_weight():
    score, matched = score_job(
        make_job("Data Analyst", "You will build machine learning pipelines."),
        KEYWORDS,
    )
    assert score == 2.0
    assert matched == ["machine learning"]


def test_no_match_scores_zero():
    score, matched = score_job(make_job("Sales Manager"), KEYWORDS)
    assert score == 0.0
    assert matched == []


def test_word_boundaries_respected():
    score, matched = score_job(make_job("MontyPythonista"), KEYWORDS)
    assert score == 0.0
    assert matched == []
