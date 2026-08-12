"""One-off/maintenance script: runs the Gemini AI fallback (see
ai_classify.py) against every already-scraped vacancy currently at
needs_review with no functiegroep - the backlog that built up before this
fallback existed, or after a scrape run that didn't trigger it.

Why this is needed: run.py's per-vacancy AI fallback only fires inline
during a scrape, and skips the request entirely when an existing row's
content_hash is unchanged (to avoid spending an API call re-asking about a
title it has already seen) - so simply re-running a scraper does not
retroactively apply this to an existing backlog. This script bypasses that
cache check on purpose, since a one-time backfill is exactly the case
where you do want to ask, once, for every row still sitting unclassified.

Never touches a 'manual' or already-decided row - only
classification_status = 'needs_review' with job_family_id IS NULL.

    PYTHONPATH=src python scripts/backfill_ai_classification.py [--dry-run] [--limit N]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.ai_classify import classify_with_ai
from scraper.config import CONFIG
from scraper.db import SupabaseRepo

logger = logging.getLogger("scraper.backfill_ai_classification")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    parser.add_argument(
        "--limit", type=int, default=None, help="Only process the first N rows (for a quick test)"
    )
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    if not CONFIG.gemini_api_key:
        logger.error("GEMINI_API_KEY is not set - nothing to do.")
        return 1

    job_family_ids = repo.get_job_family_ids()
    job_family_names = list(job_family_ids.keys())

    res = (
        repo.client.table("vacancies")
        .select("id, original_title, description")
        .eq("is_active", True)
        .eq("classification_status", "needs_review")
        .is_("job_family_id", "null")
        .execute()
    )
    rows = res.data
    if args.limit:
        rows = rows[: args.limit]

    family_count = excluded_count = unresolved_count = 0
    for row in rows:
        result = classify_with_ai(row["original_title"], row["description"], job_family_names)
        if result is None:
            unresolved_count += 1
            continue

        if result.decision == "family":
            family_count += 1
            logger.info(
                "%s -> %s (%s)", row["original_title"], result.family_name, result.reason
            )
            if not args.dry_run:
                repo.client.table("vacancies").update(
                    {
                        "job_family_id": job_family_ids[result.family_name],
                        "classification_status": "ai_classified",
                        "ai_reason": result.reason,
                    }
                ).eq("id", row["id"]).execute()
        else:  # "excluded"
            excluded_count += 1
            logger.info("%s -> excluded (%s)", row["original_title"], result.reason)
            if not args.dry_run:
                repo.client.table("vacancies").update(
                    {
                        "classification_status": "excluded",
                        "excluded_reason": f"ai: {result.reason}",
                    }
                ).eq("id", row["id"]).execute()

    logger.info(
        "Done. %d/%d rows -> family, %d -> excluded, %d left needs_review (unknown/failed).",
        family_count,
        len(rows),
        excluded_count,
        unresolved_count,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
