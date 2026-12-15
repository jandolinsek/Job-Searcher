from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from .deadline import extract_deadline
from .http import clean_text
from .models import Job

_JOBISH_RE = re.compile(
    r"(job|jobs|karriere|career|stellenangebot|stellenanzeige|vacanc|position|"
    r"offene|open[- ]?position|werkstudent|praktikum|internship|senior|junior)",
    re.IGNORECASE,
)


def _json_ld_docs(soup: BeautifulSoup) -> list[dict]:
    docs: list[dict] = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        queue = data if isinstance(data, list) else [data]
        for item in queue:
            if isinstance(item, dict):
                if item.get("@graph"):
                    queue.extend(g for g in item["@graph"] if isinstance(g, dict))
                docs.append(item)
    return docs


def _job_posting(soup: BeautifulSoup) -> dict | None:
    for doc in _json_ld_docs(soup):
        types = doc.get("@type")
        type_names = types if isinstance(types, list) else [types]
        if any(isinstance(t, str) and t.lower() == "jobposting" for t in type_names):
            return doc
    return None


def _field_from_jsonld(posting: dict) -> dict:
    company = ""
    hiring = posting.get("hiringOrganization") or {}
    if isinstance(hiring, dict):
        company = clean_text(hiring.get("name"))

    location = ""
    job_location = posting.get("jobLocation")
    if isinstance(job_location, dict):
        address = job_location.get("address") or {}
        if isinstance(address, dict):
            location = clean_text(address.get("addressLocality") or address.get("addressRegion"))
    elif isinstance(job_location, list) and job_location:
        first = job_location[0]
        if isinstance(first, dict):
            address = first.get("address") or {}
            location = clean_text(address.get("addressLocality") or "")

    description = posting.get("description") or ""
    if isinstance(description, dict):
        description = description.get("@value", "")
    return {"company": company, "location": location, "description": str(description)}


def extract_job_fields(html: str, url: str, source: str, fallback_title: str = "") -> Job | None:
    soup = BeautifulSoup(html, "lxml")

    posting = _job_posting(soup)
    fields = _field_from_jsonld(posting) if posting else {}

    title = clean_text(posting.get("title")) if posting else ""
    if not title:
        og_title = soup.find("meta", property="og:title")
        title = clean_text(og_title.get("content")) if og_title else ""
    if not title:
        h1 = soup.find("h1")
        title = clean_text(h1.get_text()) if h1 else ""
    if not title:
        title_tag = soup.find("title")
        title = clean_text(title_tag.get_text()) if title_tag else ""
    title = re.sub(r"\s*[\|\-\u2013\u2014].*?\|\s*LinkedIn\s*Jobs\s*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*\|\s*LinkedIn\s*Jobs\s*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*[\|\-\u2013\u2014]\s*(job|karriere|careers).*$", "", title, flags=re.IGNORECASE)
    if not title:
        title = clean_text(fallback_title)
    if not title:
        return None

    company = fields.get("company") or ""
    if not company:
        site_name = soup.find("meta", property="og:site_name")
        company = clean_text(site_name.get("content")) if site_name else ""
    if not company:
        company = clean_text(soup.title.get_text()) if soup.title else ""

    location = fields.get("location") or ""
    if not location:
        meta_loc = soup.find("meta", attrs={"name": "location"})
        location = clean_text(meta_loc.get("content")) if meta_loc else ""

    description = fields.get("description") or ""
    if not description:
        meta_desc = soup.find("meta", attrs={"name": "description"})
        description = clean_text(meta_desc.get("content")) if meta_desc else ""
    if not description:
        paragraphs = [clean_text(p.get_text()) for p in soup.find_all("p")]
        description = " ".join(p for p in paragraphs if len(p) > 40)[:5000]

    job = Job(
        title=title,
        company=company,
        location=location,
        url=url,
        source=source,
        description=description,
    )
    job.deadline = extract_deadline(description) or extract_deadline(soup.get_text(" ")[:8000])
    return job


def is_jobish_link(text: str, href: str) -> bool:
    return bool(_JOBISH_RE.search(text or "")) or bool(_JOBISH_RE.search(href or ""))
