"""One-off/maintenance script: re-classifies benefit_* / vacation_days /
benefits_detail for every vacancy with the current benefits_classify.py
logic and updates rows where it disagrees with what's stored.

Why this is needed: content_hash does not cover the benefit fields, so
adding/changing benefits_classify.py after vacancies were already scraped
does NOT backfill them - a normal scrape run sees an unchanged content_hash
and skips the update. Run this once after deploying benefits_classify.py
(and again after changing its keyword rules or benefits_taxonomy.py) to
backfill existing data.

Only applies rule_type="benefit_override" manual rules per vacancy's
original_title (equals match) - the same matching manual_rules.py's
apply_benefit_overrides does during a real scrape, so a saved /controle
correction is never clobbered by this backfill.

    PYTHONPATH=src python scripts/backfill_benefits.py [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import sys

from scraper.benefits_classify import classify_benefits_v2, legacy_benefits_from_v2
from scraper.config import CONFIG
from scraper.db import SupabaseRepo
from scraper.manual_rules import apply_benefit_overrides
from scraper.models import ScrapedVacancy

logger = logging.getLogger("scraper.backfill_benefits")

LEGACY_FIELDS = [
    "benefit_bonus",
    "benefit_travel_allowance",
    "benefit_pension",
    "benefit_training_budget",
    "benefit_lease_car",
    "benefit_shift_allowance",
    "vacation_days",
]
ALL_FIELDS = LEGACY_FIELDS + ["benefits_detail"]


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Only report, don't write")
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)
    res = (
        repo.client.table("vacancies")
        .select(
            "id, company_id, original_title, vacancy_url, description, requirements, benefits, "
            + ", ".join(ALL_FIELDS)
        )
        .execute()
    )
    manual_rules = repo.get_active_manual_rules()

    changed = 0
    for row in res.data:
        detail = classify_benefits_v2(row["description"], row["requirements"], row["benefits"])
        # A minimal ScrapedVacancy just to reuse the exact same
        # _rule_matches logic a real scrape run applies - only the fields
        # benefit_override rules can match on need to be real.
        scraped = ScrapedVacancy(
            original_title=row["original_title"],
            vacancy_url=row["vacancy_url"],
        )
        detail = apply_benefit_overrides(
            detail, scraped, None, manual_rules, row["company_id"]
        )
        legacy = legacy_benefits_from_v2(detail)

        new_values = {
            "benefit_bonus": legacy.benefit_bonus,
            "benefit_travel_allowance": legacy.benefit_travel_allowance,
            "benefit_pension": legacy.benefit_pension,
            "benefit_training_budget": legacy.benefit_training_budget,
            "benefit_lease_car": legacy.benefit_lease_car,
            "benefit_shift_allowance": legacy.benefit_shift_allowance,
            "vacation_days": legacy.vacation_days,
            "benefits_detail": detail,
        }
        old_values = {field: row[field] for field in ALL_FIELDS}

        if new_values == old_values:
            continue

        changed += 1
        logger.info(
            "%s: %s -> %s (%s)",
            row["original_title"],
            {k: old_values[k] for k in LEGACY_FIELDS},
            {k: new_values[k] for k in LEGACY_FIELDS},
            row["id"],
        )
        if not args.dry_run:
            repo.client.table("vacancies").update(new_values).eq("id", row["id"]).execute()

    logger.info(
        "Done. %d/%d vacancies %s.", changed, len(res.data), "would change" if args.dry_run else "updated"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
