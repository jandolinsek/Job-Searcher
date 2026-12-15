from __future__ import annotations

from crawler.extract import extract_job_fields, is_jobish_link

HTML = """
<html><head>
<title>Backend Engineer - Example Corp</title>
<meta property="og:site_name" content="Example Corp">
<script type="application/ld+json">
{"@type": "JobPosting", "title": "Backend Engineer",
 "hiringOrganization": {"name": "Example Corp"},
 "jobLocation": {"address": {"addressLocality": "Vienna"}},
 "description": "Build APIs. Application deadline: 2026-02-20."}
</script>
</head><body><h1>Backend Engineer</h1></body></html>
"""


def test_extract_from_jsonld():
    job = extract_job_fields(HTML, "https://example.com/job/1", "test")
    assert job is not None
    assert job.title == "Backend Engineer"
    assert job.company == "Example Corp"
    assert job.location == "Vienna"
    assert job.deadline is not None


def test_jobish_links():
    assert is_jobish_link("Open positions", "https://x/careers")
    assert is_jobish_link("", "https://x/jobs/python-dev")
    assert not is_jobish_link("About us", "https://x/about")
