"""Pure classification pipeline: turns one ScrapedVacancy into a VacancyRecord.

Kept free of any database/network calls so it can be unit tested directly.
"""
from __future__ import annotations

from .benefits_classify import classify_benefits_v2, legacy_benefits_from_v2
from .dedup import compute_content_hash
from .manual_rules import apply_benefit_overrides, apply_manual_rules
from .models import ScrapedVacancy, VacancyRecord
from .normalization import TitleNormalizer
from .relevance import excluded_reason as find_excluded_reason
from .salary import parse_salary


def _classification_status(
    manual_applied: bool,
    manual_excluded: bool,
    matched_exclusion_keyword: str | None,
    job_family_id: str | None,
    location: str | None,
) -> str:
    if manual_excluded:
        # A human explicitly marked this title as not relevant via
        # /controle - wins over everything else, including a plain
        # "manual" classification (the point is it shouldn't show at all).
        return "excluded"
    if manual_applied:
        # A human already reviewed and assigned this vacancy - that
        # decision always wins over the automatic exclusion keyword list.
        return "manual"
    if matched_exclusion_keyword is not None:
        return "excluded"
    if job_family_id is None:
        return "needs_review"
    if not location:
        return "needs_review"
    return "auto"


def build_vacancy_record(
    company_id: str,
    scraped: ScrapedVacancy,
    normalizer: TitleNormalizer,
    manual_rules: list[dict] | None = None,
) -> VacancyRecord:
    normalization = normalizer.normalize(scraped.original_title)

    (
        scraped,
        normalization,
        salary_override,
        manual_applied,
        manual_excluded,
    ) = apply_manual_rules(scraped, normalization, manual_rules or [], company_id)

    parsed_salary = salary_override if salary_override is not None else parse_salary(
        scraped.salary_text
    )
    content_hash = compute_content_hash(
        scraped.original_title, scraped.description, parsed_salary.salary_text
    )
    benefits_detail = classify_benefits_v2(
        scraped.description, scraped.requirements, scraped.benefits
    )
    benefits_detail = apply_benefit_overrides(
        benefits_detail, scraped, normalization.job_family_name, manual_rules or [], company_id
    )
    parsed_benefits = legacy_benefits_from_v2(benefits_detail)
    matched_exclusion_keyword = (
        None if manual_applied else find_excluded_reason(scraped.original_title)
    )
    status = _classification_status(
        manual_applied,
        manual_excluded,
        matched_exclusion_keyword,
        normalization.job_family_id,
        scraped.location,
    )
    # Never let an excluded vacancy keep a job_family_id from a broad alias
    # (e.g. the bare "engineer" fallback tagging "IT Workplace Support
    # Engineer" as "Technisch engineer") - it doesn't belong to SMT's job
    # taxonomy at all, so it must not show up when grouping by family
    # either, regardless of any view that forgets to filter by status.
    job_family_id = None if status == "excluded" else normalization.job_family_id

    return VacancyRecord(
        company_id=company_id,
        external_id=scraped.external_id,
        original_title=scraped.original_title,
        normalized_title=normalization.normalized_title,
        job_family_id=job_family_id,
        # Senioriteit wordt niet meer bijgehouden - seniority_level/
        # confidence/reason blijven op hun neutrale default staan
        # (VacancyRecord.seniority_level = "onbekend", confidence = 0.0).
        location=scraped.location,
        province=scraped.province,
        hours_min=scraped.hours_min,
        hours_max=scraped.hours_max,
        salary_min=parsed_salary.salary_min,
        salary_max=parsed_salary.salary_max,
        salary_period=parsed_salary.salary_period,
        salary_min_fte=parsed_salary.salary_min_fte,
        salary_max_fte=parsed_salary.salary_max_fte,
        salary_text=parsed_salary.salary_text,
        salary_published=parsed_salary.salary_published,
        salary_period_assumed=parsed_salary.salary_period_assumed,
        education_level=scraped.education_level,
        experience_min_years=None,
        description=scraped.description,
        requirements=scraped.requirements,
        benefits=scraped.benefits,
        benefit_bonus=parsed_benefits.benefit_bonus,
        benefit_travel_allowance=parsed_benefits.benefit_travel_allowance,
        benefit_pension=parsed_benefits.benefit_pension,
        benefit_training_budget=parsed_benefits.benefit_training_budget,
        benefit_lease_car=parsed_benefits.benefit_lease_car,
        benefit_shift_allowance=parsed_benefits.benefit_shift_allowance,
        vacation_days=parsed_benefits.vacation_days,
        benefits_detail=benefits_detail,
        vacancy_url=scraped.vacancy_url,
        published_at=scraped.published_at.isoformat() if scraped.published_at else None,
        content_hash=content_hash,
        classification_status=status,
        excluded_reason=(
            "manual: handmatig uitgesloten via /controle"
            if manual_excluded
            else matched_exclusion_keyword
            if status == "excluded"
            else None
        ),
        raw_data=scraped.raw_data,
    )
