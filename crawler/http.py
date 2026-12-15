from __future__ import annotations

import unicodedata


def fetch(session, url: str, timeout: int) -> str | None:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9,de;q=0.8",
    }
    try:
        response = session.get(url, headers=headers, timeout=timeout)
    except Exception:
        return None
    if response.status_code != 200:
        return None
    return response.text


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(str(text).split())
