from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from .config import email_settings
from .deadline import days_left
from .models import Job

logger = logging.getLogger(__name__)


def build_message(due: list[Job], days_before: int) -> EmailMessage:
    lines = [
        f"{len(due)} application deadline(s) within {days_before} day(s):", "",
    ]
    for job in sorted(due, key=lambda j: (j.deadline or __import__("datetime").date.max)):
        left = days_left(job.deadline)
        when = "TODAY" if left == 0 else f"in {left} day(s)"
        lines.append(f"- {job.title} @ {job.company} ({when})")
        lines.append(f"  {job.url}")
        lines.append("")
    lines.append("Sent by your job crawler.")

    message = EmailMessage()
    message["Subject"] = f"[Job crawler] {len(due)} deadline(s) within {days_before} days"
    message.set_content("\n".join(lines))
    return message


def send_deadline_alert(due: list[Job], days_before: int) -> None:
    settings = email_settings()
    missing = [k for k in ("host", "user", "password", "to") if not settings.get(k)]
    if missing:
        raise RuntimeError(
            "Email alert configured but missing SMTP settings: "
            + ", ".join(f"SMTP_{k.upper()}" for k in missing)
            + " (and ALERT_TO)"
        )

    message = build_message(due, days_before)
    message["From"] = settings["user"]
    message["To"] = settings["to"]

    with smtplib.SMTP(settings["host"], settings["port"], timeout=30) as server:
        server.starttls()
        server.login(settings["user"], settings["password"])
        server.send_message(message)
    logger.info("Sent deadline alert to %s", settings["to"])
