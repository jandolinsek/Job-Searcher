from __future__ import annotations

from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .deadline import days_left
from .models import Job

HEADERS = [
    "Score", "Title", "Company", "Location", "Deadline", "Days left",
    "Matched keywords", "Type", "Source", "URL", "First seen", "Notes",
]

_SOON_FILL = PatternFill("solid", fgColor="FFF2CC")
_TODAY_FILL = PatternFill("solid", fgColor="F8CBAD")


def write_spreadsheet(jobs: list[Job], path: str, first_seen: dict[str, str] | None = None) -> None:
    first_seen = first_seen or {}
    ranked = sorted(jobs, key=lambda j: (-j.score, j.deadline or date.max, j.title.lower()))

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Jobs"
    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    for job in ranked:
        left = days_left(job.deadline)
        sheet.append([
            round(job.score, 1),
            job.title,
            job.company,
            job.location,
            job.deadline.isoformat() if job.deadline else "",
            left if left is not None else "",
            ", ".join(job.matched_keywords),
            "Unsolicited" if job.unsolicited else "Posted job",
            job.source,
            job.url,
            first_seen.get(job.dedup_key, ""),
            job.notes,
        ])
        if left is not None and job.deadline >= date.today():
            row_index = sheet.max_row
            fill = _TODAY_FILL if left <= 3 else _SOON_FILL
            for cell in sheet[row_index]:
                cell.fill = fill

    widths = [8, 45, 25, 20, 12, 10, 28, 13, 12, 60, 12, 30]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    for row in sheet.iter_rows(min_row=2):
        row[9].alignment = Alignment(wrap_text=False)

    workbook.save(path)
