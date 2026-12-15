from __future__ import annotations

import argparse
import logging
import sys

from crawler.config import load_config
from crawler.pipeline import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crawl job boards and rank postings by keyword weight.")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Do not write the spreadsheet or send email")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = load_config(args.config)
    summary = run(config, dry_run=args.dry_run)
    print(
        f"{summary.new_jobs} new job(s), {summary.total_jobs} total, "
        f"{summary.due_alerts} deadline alert(s) -> {summary.spreadsheet}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
