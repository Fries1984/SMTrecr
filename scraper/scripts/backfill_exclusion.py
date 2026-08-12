"""One-off/maintenance script: applies the current relevance.py keyword
list to every already-scraped vacancy that hasn't been manually reviewed,
marking newly-matching ones as excluded.

Why this is needed: content_hash does not depend on classification_status,
so a normal scrape run sees an unchanged hash and skips re-classifying
already-scraped vacancies. Run this after adding/changing exclusion
keywords in relevance.py to backfill existing data. Never touches a
'manual' vacancy - a human's decision always wins over the keyword list.
This only ever adds exclusions; if a keyword is later removed from the
list, previously-excluded rows are not automatically un-excluded (fix
those individually via /controle).

    PYTHONPATH=src python scripts/backfill_exclusion.py [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.config import CONFIG
from scraper.db import SupabaseRepo
from scraper.relevance import excluded_reason

logger = logging.getLogger("scraper.backfill_exclusion")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    res = (
        repo.client.table("vacancies")
        .select("id, original_title, classification_status, job_family_id")
        .neq("classification_status", "manual")
        .neq("classification_status", "excluded")
        .execute()
    )

    changed = 0
    for row in res.data:
        keyword = excluded_reason(row["original_title"])
        if keyword is None:
            continue

        changed += 1
        logger.info(
            "%s: %s -> excluded (keyword: %r)",
            row["original_title"],
            row["classification_status"],
            keyword,
        )
        if not args.dry_run:
            repo.client.table("vacancies").update(
                {
                    "classification_status": "excluded",
                    "excluded_reason": keyword,
                    "job_family_id": None,
                }
            ).eq("id", row["id"]).execute()

    logger.info(
        "Done. %d/%d vacancies %s excluded.",
        changed,
        len(res.data),
        "would be marked" if args.dry_run else "marked",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
