from __future__ import annotations

from datetime import date, timedelta

from crawler.deadline import days_left, extract_deadline


def test_english_deadline_phrase():
    text = "We are looking forward to your application. Application deadline: 15.08.2025."
    assert extract_deadline(text) == date(2025, 8, 15)


def test_german_deadline_phrase():
    text = "Bewerbungsfrist: 3. M\u00e4rz 2026"
    assert extract_deadline(text) == date(2026, 3, 3)


def test_iso_date_near_deadline():
    text = "Apply by 2026-01-31 to join the team."
    assert extract_deadline(text) == date(2026, 1, 31)


def test_month_name_without_year_resolves_to_future():
    next_month = date.today() + timedelta(days=30)
    text = f"Closing date: {next_month.day}. July" if next_month.month == 7 else (
        f"Closing date: {next_month.day}. {next_month.strftime('%B')}"
    )
    parsed = extract_deadline(text)
    assert parsed is not None
    assert parsed.year in (date.today().year, date.today().year + 1)
    assert parsed.day == next_month.day


def test_no_deadline_returns_none():
    assert extract_deadline("Great team, great coffee.") is None


def test_days_left():
    assert days_left(date.today()) == 0
    assert days_left(date.today() + timedelta(days=6)) == 6
    assert days_left(None) is None
