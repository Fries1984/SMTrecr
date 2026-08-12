"""CLI entrypoint: run one or more scrapers end-to-end against Supabase.

Every company is identified by its `companies.slug`. A company with a
dedicated scraper class registered in SITE_SCRAPERS uses it; any other
company falls back to GenericScraper as long as it has a careers_url set
(see sites/generic.py) - so scraping "just works" for a newly-added company,
at the cost of being less reliable than a hand-built scraper for that site.

Usage:
    python -m scraper.run zeppelin-cat
    python -m scraper.run --all
"""
from __future__ import annotations

import argparse
import logging
import sys
from collections import defaultdict
from datetime import datetime, timezone

from dateutil import parser as dateutil_parser

from .ai_classify import (
    classify_with_ai,
    determine_salary_period_with_ai,
    extract_location_with_ai,
    suggest_benefits_with_ai,
)
from .base_scraper import BaseScraper
from .config import CONFIG
from .db import SupabaseRepo
from .dedup import should_close_vacancy
from .location import province_for_city
from .models import VacancyRecord
from .normalization import TitleNormalizer, load_aliases_from_rows
from .pipeline import build_vacancy_record
from .salary import to_month_fte
from .sites.generic import GenericScraper
from .sites.zeppelin import ZeppelinScraper

# Keyed by companies.slug - the site-specific scraper to use for that
# company. Any company slug not listed here falls back to GenericScraper.
SITE_SCRAPERS: dict[str, type[BaseScraper]] = {
    ZeppelinScraper.company_slug: ZeppelinScraper,
}

logger = logging.getLogger("scraper.run")


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return dateutil_parser.isoparse(value)


def resolve_scraper(company: dict) -> BaseScraper:
    """Picks the dedicated scraper class for this company's slug, or falls
    back to GenericScraper(careers_url) when none is registered."""
    slug = company["slug"]
    scraper_cls = SITE_SCRAPERS.get(slug)
    if scraper_cls is not None:
        return scraper_cls()

    careers_url = company.get("careers_url")
    if not careers_url:
        raise RuntimeError(
            f"Company '{slug}' has no dedicated scraper and no careers_url set - "
            "add a vacaturepagina URL via /instellingen/bedrijven first."
        )
    return GenericScraper(company_slug=slug, base_url=careers_url)


def _write_snapshots(repo: SupabaseRepo, company_id: str) -> None:
    """Writes today's company_snapshots + job_family_salary_snapshots rows
    from the current active-vacancy state, so trend charts have something
    to plot over time. Never fabricates a salary average for a family with
    zero published-salary vacancies that day - it simply gets no row.
    """
    snapshot_date = datetime.now(timezone.utc).date().isoformat()
    rows = repo.get_active_vacancies_for_snapshot(company_id)
    repo.upsert_company_snapshot(company_id, snapshot_date, len(rows))

    by_family: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        family_id = row.get("job_family_id")
        if not family_id:
            continue
        if row.get("salary_min_fte") is None or row.get("salary_max_fte") is None:
            continue
        by_family[family_id].append(row)

    salary_rows = []
    for family_id, family_rows in by_family.items():
        count = len(family_rows)
        avg_min = sum(r["salary_min_fte"] for r in family_rows) / count
        avg_max = sum(r["salary_max_fte"] for r in family_rows) / count
        salary_rows.append(
            {
                "job_family_id": family_id,
                "vacancy_count": count,
                "avg_salary_min_fte": round(avg_min, 2),
                "avg_salary_max_fte": round(avg_max, 2),
            }
        )
    repo.upsert_job_family_salary_snapshots(company_id, snapshot_date, salary_rows)


# Below this many regex-detected benefit categories, a vacancy is worth one
# extra Gemini call to check the handful of soft/narrative categories
# regex struggles with (see ai_classify.BENEFIT_AI_FALLBACK_KEYS) - most
# real postings mention at least a couple of benefits in plain text, so a
# near-empty benefits_detail more likely means the regex pass genuinely
# missed something than that the posting has nothing to offer.
_FEW_BENEFITS_THRESHOLD = 2


def _needs_ai_fallback(record: VacancyRecord) -> bool:
    """Mirrors the conditions _apply_ai_fallbacks checks internally - used
    at the call site so a fully-resolved, confident vacancy skips the extra
    find_vacancy() lookup entirely instead of paying for a DB round trip
    that would immediately conclude there's nothing to do."""
    if record.classification_status in ("manual", "excluded"):
        return False
    missing_family = (
        record.classification_status == "needs_review" and record.job_family_id is None
    )
    missing_location = record.location is None
    unclear_salary_period = record.salary_published and record.salary_min_fte is None
    few_benefits = (
        len(record.benefits_detail) < _FEW_BENEFITS_THRESHOLD and bool(record.description)
    )
    return missing_family or missing_location or unclear_salary_period or few_benefits


def _apply_ai_fallbacks(
    repo: SupabaseRepo,
    company_id: str,
    record: VacancyRecord,
    job_family_ids: dict[str, str],
) -> VacancyRecord:
    """Asks Gemini for whatever the rule-based pipeline is still missing on
    this vacancy - functiegroep/relevantie, locatie, and/or salarisperiode,
    in that order, each independently gated on whether it's actually still
    needed (see the three `if` blocks below, which mirror /controle's
    review-queue conditions exactly - resolving one here means it never
    lands in that queue for a human to look at).
    Every sub-fallback leaves `record` untouched on any failure - no API
    key, a request error, or the model saying "unknown" - so a fallback
    failure never regresses anything, it just leaves that field exactly
    as uncertain as the rules already found it.

    Skips ALL of the above entirely when an existing row for this exact
    vacancy_url already has this exact content_hash: the content hasn't
    changed since a previous run already asked whatever it was going to
    ask (and either got an answer already reflected in the stored row, or
    got "unknown" and re-asking the same question would just spend another
    API call for the same non-answer).
    """
    if record.classification_status == "manual":
        return record  # a human's correction always wins, never touched by AI

    existing = repo.find_vacancy(company_id, record.vacancy_url)
    if existing is not None and existing["content_hash"] == record.content_hash:
        return record

    if record.classification_status == "needs_review" and record.job_family_id is None:
        result = classify_with_ai(
            record.original_title, record.description, list(job_family_ids.keys())
        )
        if result is not None:
            if result.decision == "family":
                record = record.model_copy(
                    update={
                        "job_family_id": job_family_ids[result.family_name],
                        "classification_status": "ai_classified",
                        "ai_reason": result.reason,
                    }
                )
            else:  # "excluded" - classify_with_ai never returns anything else
                record = record.model_copy(
                    update={
                        "job_family_id": None,
                        "classification_status": "excluded",
                        "excluded_reason": f"ai: {result.reason}",
                    }
                )

    if record.classification_status == "excluded":
        return record  # not a real vacancy for SMT's purposes - nothing else to refine

    if record.location is None:
        location_result = extract_location_with_ai(record.original_title, record.description)
        if location_result is not None:
            record = record.model_copy(
                update={
                    "location": location_result.location,
                    "province": province_for_city(location_result.location),
                }
            )

    if record.salary_published and record.salary_min_fte is None:
        period_result = determine_salary_period_with_ai(
            record.salary_text, record.salary_min, record.salary_max
        )
        if period_result is not None:
            record = record.model_copy(
                update={
                    "salary_period": period_result.period,
                    "salary_min_fte": to_month_fte(record.salary_min, period_result.period)
                    if record.salary_min is not None
                    else None,
                    "salary_max_fte": to_month_fte(record.salary_max, period_result.period)
                    if record.salary_max is not None
                    else None,
                    # An AI-inferred period is the same "not a literal
                    # per-uur/maand/jaar match" situation the rule-based
                    # regex parser's own assumption path already flags -
                    # reuses the existing "*" marker in the dashboard
                    # rather than needing a new one.
                    "salary_period_assumed": True,
                }
            )

    if len(record.benefits_detail) < _FEW_BENEFITS_THRESHOLD and record.description:
        ai_benefits = suggest_benefits_with_ai(record.original_title, record.description)
        if ai_benefits:
            # setdefault semantics: Gemini only fills categories the regex
            # pass found nothing for, never overrides an existing (regex or
            # manual) detection - same "rules stay authoritative" contract
            # as every other AI fallback in this module.
            merged = dict(record.benefits_detail)
            for key, entry in ai_benefits.items():
                merged.setdefault(key, entry)
            record = record.model_copy(update={"benefits_detail": merged})

    return record


def run_scraper(company_slug: str, repo: SupabaseRepo) -> None:
    company = repo.get_company_by_slug(company_slug)
    if company is None:
        raise RuntimeError(
            f"No company with slug '{company_slug}' found. "
            "Add it via /instellingen/bedrijven or a seed migration first."
        )
    company_id = company["id"]
    scraper = resolve_scraper(company)

    job_family_ids = repo.get_job_family_ids()
    aliases = load_aliases_from_rows(repo.get_title_alias_rows())
    normalizer = TitleNormalizer(aliases=aliases, job_family_ids=job_family_ids)
    manual_rules = repo.get_active_manual_rules()

    run_row = repo.start_scrape_run(company_id, scraper.name)
    run_id = run_row["id"]
    logger.info("Started scrape_run %s for %s (%s)", run_id, company_slug, scraper.name)

    scraped_vacancies = scraper.run()

    found_urls: set[str] = set()
    created = updated = unchanged = 0
    for scraped in scraped_vacancies:
        found_urls.add(scraped.vacancy_url)
        try:
            record = build_vacancy_record(company_id, scraped, normalizer, manual_rules)
            if _needs_ai_fallback(record):
                # The rule-based pipeline left something unresolved -
                # last resort before it sits in a /controle review queue
                # indefinitely.
                record = _apply_ai_fallbacks(repo, company_id, record, job_family_ids)
            action = repo.upsert_vacancy(record)
        except Exception as exc:
            # One malformed vacancy (an unusual salary format, say - see
            # tests/test_salary.py's French "K€" case) must never abort the
            # whole company's run and lose every other already-classified
            # vacancy. Still counted as "found" above so the dedup/closing
            # logic doesn't mistake "we couldn't classify it" for "the
            # posting disappeared".
            logger.exception(
                "Skipping vacancy for %s: %s", company_slug, scraped.vacancy_url
            )
            scraper.errors.append(f"{scraped.vacancy_url}: {exc}")
            continue
        if action == "created":
            created += 1
        elif action == "updated":
            updated += 1
        else:
            unchanged += 1

    closed = 0
    previous_started_at = _parse_dt(
        repo.get_previous_successful_run_started_at(company_id, run_id)
    )
    for row in repo.get_active_vacancies(company_id):
        if row["vacancy_url"] in found_urls:
            continue
        last_seen_at = _parse_dt(row["last_seen_at"])
        if last_seen_at and should_close_vacancy(last_seen_at, previous_started_at):
            repo.close_vacancy(row["id"])
            closed += 1

    if scraper.errors and scraped_vacancies:
        status = "partial"
    elif scraper.errors and not scraped_vacancies:
        status = "failed"
    else:
        status = "success"

    repo.finish_scrape_run(
        run_id,
        status=status,
        vacancies_found=len(scraped_vacancies),
        vacancies_created=created,
        vacancies_updated=updated,
        vacancies_closed=closed,
        errors=scraper.errors,
    )

    try:
        _write_snapshots(repo, company_id)
    except Exception:
        logger.exception(
            "Writing trend snapshots for %s failed - scrape_runs result above is unaffected",
            company_slug,
        )

    logger.info(
        "Finished %s: found=%d created=%d updated=%d unchanged=%d closed=%d errors=%d status=%s",
        company_slug,
        len(scraped_vacancies),
        created,
        updated,
        unchanged,
        closed,
        len(scraper.errors),
        status,
    )


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=getattr(logging, CONFIG.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Run recruitment intelligence scrapers")
    parser.add_argument(
        "companies", nargs="*", help="Company slugs to scrape, e.g. zeppelin-cat"
    )
    parser.add_argument(
        "--all", action="store_true", help="Run every active company with a usable scraper"
    )
    args = parser.parse_args(argv)

    repo = SupabaseRepo(CONFIG)

    if args.all:
        slugs = [
            c["slug"]
            for c in repo.get_active_companies()
            if c["slug"] in SITE_SCRAPERS or c.get("careers_url")
        ]
    else:
        slugs = args.companies
    if not slugs:
        parser.error("Specify one or more company slugs, or use --all")

    exit_code = 0
    for slug in slugs:
        try:
            run_scraper(slug, repo)
        except Exception:
            logger.exception("Scraper for company '%s' crashed", slug)
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
