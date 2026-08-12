"""One-off/maintenance script: runs the Gemini AI fallbacks for
locatie and salarisperiode (see ai_classify.py) against every
already-scraped, currently-active vacancy sitting in the matching
/controle review queue - the backlog that built up before these
fallbacks existed.

Why this is needed: run.py's per-vacancy AI fallbacks only fire inline
during a scrape, and skip the request entirely when an existing row's
content_hash is unchanged (to avoid spending an API call re-asking about
content it has already seen) - so simply re-running a scraper does not
retroactively apply this to an existing backlog. This script bypasses
that cache check on purpose, since a one-time backfill is exactly the
case where you do want to ask, once, for every row still sitting
unresolved.

Never touches a 'manual' or 'excluded' row - a human's correction, or an
already-settled "not relevant" decision, always wins. See
backfill_ai_classification.py for the separate "no functiegroep at all"
backfill.

    PYTHONPATH=src python scripts/backfill_ai_review_queues.py [--dry-run] [--limit N]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.ai_classify import (
    determine_salary_period_with_ai,
    extract_location_with_ai,
)
from scraper.config import CONFIG
from scraper.db import SupabaseRepo
from scraper.location import province_for_city
from scraper.salary import to_month_fte

logger = logging.getLogger("scraper.backfill_ai_review_queues")


def backfill_location(repo: SupabaseRepo, dry_run: bool, limit: int | None) -> int:
    res = (
        repo.client.table("vacancies")
        .select("id, original_title, description")
        .eq("is_active", True)
        .neq("classification_status", "excluded")
        .neq("classification_status", "manual")
        .is_("location", "null")
        .execute()
    )
    rows = res.data[:limit] if limit else res.data

    changed = 0
    for row in rows:
        result = extract_location_with_ai(row["original_title"], row["description"])
        if result is None:
            continue
        changed += 1
        logger.info("%s -> %s (%s)", row["original_title"], result.location, result.reason)
        if not dry_run:
            repo.client.table("vacancies").update(
                {
                    "location": result.location,
                    "province": province_for_city(result.location),
                }
            ).eq("id", row["id"]).execute()
    logger.info("Location: %d/%d rows resolved.", changed, len(rows))
    return changed


def backfill_salary_period(repo: SupabaseRepo, dry_run: bool, limit: int | None) -> int:
    res = (
        repo.client.table("vacancies")
        .select("id, original_title, salary_text, salary_min, salary_max")
        .eq("is_active", True)
        .neq("classification_status", "excluded")
        .neq("classification_status", "manual")
        .eq("salary_published", True)
        .is_("salary_min_fte", "null")
        .execute()
    )
    rows = res.data[:limit] if limit else res.data

    changed = 0
    for row in rows:
        result = determine_salary_period_with_ai(
            row["salary_text"], row["salary_min"], row["salary_max"]
        )
        if result is None:
            continue
        changed += 1
        logger.info("%s -> %s (%s)", row["original_title"], result.period, result.reason)
        if not dry_run:
            repo.client.table("vacancies").update(
                {
                    "salary_period": result.period,
                    "salary_min_fte": to_month_fte(row["salary_min"], result.period)
                    if row["salary_min"] is not None
                    else None,
                    "salary_max_fte": to_month_fte(row["salary_max"], result.period)
                    if row["salary_max"] is not None
                    else None,
                    "salary_period_assumed": True,
                }
            ).eq("id", row["id"]).execute()
    logger.info("Salary period: %d/%d rows resolved.", changed, len(rows))
    return changed


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    parser.add_argument(
        "--limit", type=int, default=None, help="Only process the first N rows per queue"
    )
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    if not CONFIG.gemini_api_key:
        logger.error("GEMINI_API_KEY is not set - nothing to do.")
        return 1

    backfill_location(repo, args.dry_run, args.limit)
    backfill_salary_period(repo, args.dry_run, args.limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
