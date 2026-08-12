"""One-off/maintenance script: re-parses salary_text for every vacancy with
the current salary.py logic and updates salary_min/max/period/*_fte where it
disagrees with what's stored.

Why this is needed: content_hash is built from title + description +
salary_text (the raw scraped text), not the parsed numbers. So fixing a bug
in parse_salary() alone does NOT correct already-stored rows - a normal
scrape run sees an unchanged content_hash and skips the update. Run this
after any salary.py change to backfill existing data.

    PYTHONPATH=src python scripts/backfill_salary.py [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.config import CONFIG
from scraper.db import SupabaseRepo
from scraper.salary import parse_salary

logger = logging.getLogger("scraper.backfill_salary")

FIELDS = [
    "salary_min",
    "salary_max",
    "salary_period",
    "salary_min_fte",
    "salary_max_fte",
    "salary_period_assumed",
]


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    res = (
        repo.client.table("vacancies")
        .select(
            "id, original_title, salary_text, salary_min, salary_max, salary_period, "
            "salary_min_fte, salary_max_fte, salary_period_assumed"
        )
        .not_.is_("salary_text", "null")
        .execute()
    )

    changed = 0
    for row in res.data:
        parsed = parse_salary(row["salary_text"])
        new_values = {
            "salary_min": parsed.salary_min,
            "salary_max": parsed.salary_max,
            "salary_period": parsed.salary_period,
            "salary_min_fte": parsed.salary_min_fte,
            "salary_max_fte": parsed.salary_max_fte,
            "salary_period_assumed": parsed.salary_period_assumed,
        }
        old_values = {field: row[field] for field in FIELDS}

        if new_values == old_values:
            continue

        changed += 1
        logger.info(
            "%s: %s -> %s (%s)",
            row["original_title"],
            {k: old_values[k] for k in ("salary_min", "salary_max", "salary_period")},
            {k: new_values[k] for k in ("salary_min", "salary_max", "salary_period")},
            row["id"],
        )
        if not args.dry_run:
            repo.client.table("vacancies").update(new_values).eq("id", row["id"]).execute()

    logger.info("Done. %d/%d vacancies %s.", changed, len(res.data), "would change" if args.dry_run else "updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
