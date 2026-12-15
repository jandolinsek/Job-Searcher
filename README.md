# Job Crawler

Daily web crawler that finds job postings on defined pages (currently LinkedIn's
public guest search) or any arbitrary page you list, filters them by location,
ranks them by weighted keywords, deduplicates the same posting across sites via
text similarity, and writes one Excel spreadsheet with unique jobs, links and
deadlines. It also tracks companies for unsolicited (speculative) applications
and emails you when an application deadline is one week away.

## How it works

1. **Crawl** – LinkedIn public guest search is queried per keyword and location.
   Any additional URLs in `sources.pages` are fetched and every job-looking link
   on them is followed and parsed. Pages recognize `schema.org/JobPosting`
   JSON-LD when present, with meta-tag and heading fallbacks.
2. **Rank** – each keyword has a weight; matches in the title count the full
   weight, matches in the description half. The score is the sum.
3. **Deduplicate** – postings are compared with token-sort text similarity on
   normalized title + company (threshold configurable, default 90/100). The
   same posting from different sites merges into one row; duplicates against
   previous runs are recognized via the SQLite state file.
4. **Deadlines** – extracted from the page text near deadline vocabulary
   ("deadline", "apply by", "Bewerbungsfrist", …) in ISO, European and
   month-name formats, English and German.
5. **Output** – `data/jobs.xlsx`, sorted by score, with deadline highlighting
   (amber ≤ 7 days, red ≤ 3 days) and a "Days left" column.
6. **Alerts** – one email per run listing deadlines within
   `deadline.days_before_alert` (default 7) days; each job is alerted once.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in SMTP settings, or export the variables
```

Edit `config.yaml`: keywords + weights, locations, extra pages, careers pages
for unsolicited applications, and manual entries (e.g. referral contacts).

Run once:

```bash
python main.py            # crawl, update spreadsheet, send alerts
python main.py --dry-run  # no files written, no email sent
python main.py -v         # verbose logging
```

## Daily schedule

### GitHub Actions (recommended)

The included workflow `.github/workflows/daily.yml` runs daily at 06:00 UTC,
updates `data/jobs.xlsx` and commits it back to the repo. Add these repo
secrets under *Settings → Secrets and variables → Actions*:

- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_TO`
- For Gmail, use an [App Password](https://myaccount.google.com/apppasswords).

Run it manually any time via *Actions → daily-crawl → Run workflow*.

### Own machine

`cron` (daily at 07:00):

```
0 7 * * * cd /path/to/job-crawler && /usr/bin/python3 main.py >> cron.log 2>&1
```

Windows: Task Scheduler → run `python main.py` with "Start in" set to the
project folder.

## Configuration reference (`config.yaml`)

| Key | Meaning |
| --- | --- |
| `search.locations` | e.g. `["Vienna, Austria"]` |
| `search.keywords` | `{term, weight}` list; higher weight ranks the job higher |
| `search.max_jobs_per_source` | cap per keyword/source per run |
| `dedup.similarity_threshold` | 0–100 text similarity above which two postings are the same |
| `sources.linkedin` | enable/disable the LinkedIn public search |
| `sources.pages` | any URLs to scan for job links |
| `unsolicited.careers_pages` | companies tracked for speculative applications even without a posting |
| `unsolicited.manual_entries` | rows always in the sheet (company, url, notes) |
| `deadline.days_before_alert` | email when a deadline is this many days away |
| `output.spreadsheet` / `state.db` | file paths |

## Tests

```bash
python -m pytest
```

## Fair use

Crawling is rate-limited (configurable delay) and uses LinkedIn's public,
login-free job endpoints. Respect each site's terms of service and
`robots.txt`, and keep `max_jobs_per_source` modest.
