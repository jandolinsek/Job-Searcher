from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ..extract import extract_job_fields, is_jobish_link
from ..http import fetch
from ..models import Job

logger = logging.getLogger(__name__)


def _same_site(base: str, target: str) -> bool:
    return urlparse(base).netloc == urlparse(target).netloc


def crawl_page(session, page_url: str, source: str, max_jobs: int, delay: float, timeout: int) -> Iterator[Job]:
    """Fetch an arbitrary page and follow links that look like job postings."""
    html = fetch(session, page_url, timeout)
    if html is None:
        logger.warning("Could not fetch page %s", page_url)
        return

    soup = BeautifulSoup(html, "lxml")
    site_name = soup.find("meta", property="og:site_name")
    default_company = site_name.get("content", "").strip() if site_name else ""

    seen: set[str] = set()
    candidates: list[tuple[str, str]] = []
    for link in soup.find_all("a", href=True):
        href = urljoin(page_url, link["href"])
        text = link.get_text(" ", strip=True)
        if not href.startswith("http") or href in seen:
            continue
        if is_jobish_link(text, href) or (not text and is_jobish_link("", href)):
            seen.add(href)
            candidates.append((href, text or default_company))
        if len(candidates) >= max_jobs * 3:
            break

    fetched = 0
    for href, link_text in candidates:
        if fetched >= max_jobs:
            return
        time.sleep(delay)
        job_html = fetch(session, href, timeout)
        if job_html is None:
            continue
        fetched += 1
        job = extract_job_fields(job_html, href, source, fallback_title=link_text)
        if job is None:
            continue
        if not job.company and default_company:
            job.company = default_company
        yield job


def collect_career_page(session, page_url: str, timeout: int) -> tuple[str, str]:
    """Return (company name, page text) of a careers page for unsolicited tracking."""
    html = fetch(session, page_url, timeout)
    if html is None:
        return "", ""
    soup = BeautifulSoup(html, "lxml")
    site_name = soup.find("meta", property="og:site_name")
    company = site_name.get("content", "").strip() if site_name else ""
    if not company:
        title = soup.find("title")
        company = title.get_text(strip=True) if title else urlparse(page_url).netloc
    text = soup.get_text(" ", strip=True)[:5000]
    return company, text
