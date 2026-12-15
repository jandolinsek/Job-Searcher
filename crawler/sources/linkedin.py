from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterator

from bs4 import BeautifulSoup

from ..extract import extract_job_fields
from ..http import fetch
from ..models import Job

logger = logging.getLogger(__name__)

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
JOB_URL = "https://www.linkedin.com/jobs-guest/jobs/view/{job_id}"
_VIEW_ID_RE = re.compile(r"/jobs/view/([^/?\"']+)")


def _parse_cards(html: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    cards: list[tuple[str, str]] = []
    for card in soup.select("div.base-card, li"):
        link = card.find("a", class_="base-card__full-link") or card.find(
            "a", href=_VIEW_ID_RE
        )
        if not link:
            continue
        match = _VIEW_ID_RE.search(link.get("href", ""))
        if not match:
            continue
        title_el = card.find(class_="base-search-card__title") or card.find("h3")
        title = title_el.get_text(strip=True) if title_el else link.get_text(strip=True)
        cards.append((match.group(1), title))
    return cards


def _card_details(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    company = ""
    company_el = soup.select_one(".topcard__org-name-link, .topcard__flavor--company")
    if company_el:
        company = company_el.get_text(strip=True)
    location = ""
    location_el = soup.select_one(".topcard__flavor--bullet, .top-job-post____location")
    if location_el:
        location = location_el.get_text(strip=True)
    description_el = soup.select_one(".show-more-less-html__markup, .description__text")
    description = description_el.get_text(" ", strip=True) if description_el else ""
    return {"company": company, "location": location, "description": description}


def search(session, keyword: str, location: str, max_jobs: int, delay: float, timeout: int) -> Iterator[Job]:
    """Crawl LinkedIn's public guest job search; no login required."""
    seen_ids: set[str] = set()
    for start in range(0, max_jobs, 25):
        params = {"keywords": keyword, "location": location, "start": str(start)}
        try:
            response = session.get(
                SEARCH_URL, params=params, timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/124.0"},
            )
        except Exception:
            logger.warning("LinkedIn search request failed for keyword %r", keyword)
            break
        if response.status_code != 200:
            logger.warning("LinkedIn search returned HTTP %s for keyword %r", response.status_code, keyword)
            break

        cards = _parse_cards(response.text)
        if not cards:
            break
        for job_id, title in cards:
            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)
            url = JOB_URL.format(job_id=job_id)
            time.sleep(delay)
            html = fetch(session, url, timeout)
            if html is None:
                logger.debug("Could not fetch LinkedIn job %s", job_id)
                continue
            details = _card_details(html)
            job = extract_job_fields(html, url, "linkedin", fallback_title=title)
            if job is None:
                continue
            if details["company"]:
                job.company = details["company"]
            if details["location"]:
                job.location = details["location"]
            if details["description"] and len(details["description"]) > len(job.description):
                job.description = details["description"]
            yield job
            if len(seen_ids) >= max_jobs:
                return
