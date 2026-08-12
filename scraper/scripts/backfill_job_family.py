"""One-off/maintenance script: re-runs title normalization for every vacancy
that currently has no job_family_id, using the latest aliases from the
database (including any added via /controle or a migration since the
vacancy was first scraped).

Why this is needed: content_hash does not depend on job_family_id, so a
normal scrape run sees an unchanged hash and skips re-normalizing already
scraped vacancies. Run this after adding new job_families/title_aliases to
backfill existing data. Only touches rows where job_family_id IS NULL - an
already-assigned family (auto or manual) is never overwritten. Also skips
'excluded' rows - those have a null job_family_id by design (see
relevance.py), and re-normalizing one would un-exclude it via whichever
generic alias happens to match (e.g. "IT Workplace Support Engineer" via
the bare "engineer" fallback) instead of respecting the exclusion.

    PYTHONPATH=src python scripts/backfill_job_family.py [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.config import CONFIG
from scraper.db import SupabaseRepo
from scraper.normalization import TitleNormalizer, load_aliases_from_rows

logger = logging.getLogger("scraper.backfill_job_family")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    job_family_ids = repo.get_job_family_ids()
    aliases = load_aliases_from_rows(repo.get_title_alias_rows())
    normalizer = TitleNormalizer(aliases=aliases, job_family_ids=job_family_ids)

    res = (
        repo.client.table("vacancies")
        .select("id, original_title, location, classification_status")
        .is_("job_family_id", "null")
        .neq("classification_status", "excluded")
        .execute()
    )

    changed = 0
    for row in res.data:
        result = normalizer.normalize(row["original_title"])
        if result.job_family_id is None:
            continue

        changed += 1
        status = "auto" if row["location"] else "needs_review"

        logger.info(
            "%s -> %s (status: %s -> %s)",
            row["original_title"],
            result.job_family_name,
            row["classification_status"],
            status,
        )
        if not args.dry_run:
            repo.client.table("vacancies").update(
                {
                    "job_family_id": result.job_family_id,
                    "normalized_title": result.normalized_title,
                    "classification_status": status,
                }
            ).eq("id", row["id"]).execute()

    logger.info(
        "Done. %d/%d unassigned vacancies %s a job family.",
        changed,
        len(res.data),
        "would get" if args.dry_run else "got",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
