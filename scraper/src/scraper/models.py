"""Pydantic models shared across the scraping and classification pipeline."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

SeniorityLevel = Literal["starter", "medior", "senior", "onbekend"]
SalaryPeriod = Literal["hour", "four_weeks", "month", "year"]
ClassificationStatus = Literal[
    "pending", "auto", "manual", "needs_review", "excluded", "ai_classified"
]


class ScrapedVacancy(BaseModel):
    """Raw data extracted from a job site, before normalization/classification.

    Every site-specific scraper produces a list of these. Nothing here is
    invented: fields the site does not publish are left as None.
    """

    external_id: str | None = None
    original_title: str
    location: str | None = None
    province: str | None = None

    hours_text: str | None = None
    hours_min: float | None = None
    hours_max: float | None = None

    education_level: str | None = None

    description: str | None = None
    requirements: str | None = None
    benefits: str | None = None

    salary_text: str | None = None
    """Raw sentence(s) mentioning salary, exactly as published. None if the
    vacancy does not publish a salary."""

    vacancy_url: str
    published_at: datetime | None = None

    raw_data: dict[str, Any] = Field(default_factory=dict)
    """Full extra payload (badges, HTML fragments, etc.) kept for audit/debug."""

    @field_validator("original_title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("original_title must not be blank")
        return v


class ParsedSalary(BaseModel):
    salary_min: float | None = None
    salary_max: float | None = None
    salary_period: SalaryPeriod | None = None
    salary_min_fte: float | None = None
    salary_max_fte: float | None = None
    salary_text: str | None = None
    salary_published: bool = False
    salary_period_assumed: bool = False
    """True when the source published an amount but never stated a period,
    and salary_period was defaulted to 'month' for a plausible monthly
    amount rather than read from the text. Never true when salary_period
    was actually stated."""


class ParsedBenefits(BaseModel):
    benefit_bonus: bool = False
    benefit_travel_allowance: bool = False
    benefit_pension: bool = False
    benefit_training_budget: bool = False
    benefit_lease_car: bool = False
    benefit_shift_allowance: bool = False
    vacation_days: int | None = None


class TitleNormalization(BaseModel):
    normalized_title: str | None = None
    job_family_id: str | None = None
    job_family_name: str | None = None
    matched_alias: str | None = None
    method: Literal["manual_rule", "alias_exact", "alias_contains", "unmatched"] = "unmatched"


class VacancyRecord(BaseModel):
    """Fully assembled record ready to be upserted into public.vacancies."""

    company_id: str
    external_id: str | None = None

    original_title: str
    normalized_title: str | None = None
    job_family_id: str | None = None

    seniority_level: SeniorityLevel = "onbekend"
    seniority_confidence: float = 0.0
    seniority_reason: str | None = None

    location: str | None = None
    province: str | None = None

    hours_min: float | None = None
    hours_max: float | None = None

    salary_min: float | None = None
    salary_max: float | None = None
    salary_period: SalaryPeriod | None = None
    salary_min_fte: float | None = None
    salary_max_fte: float | None = None
    salary_text: str | None = None
    salary_published: bool = False
    salary_period_assumed: bool = False

    education_level: str | None = None
    experience_min_years: float | None = None

    description: str | None = None
    requirements: str | None = None
    benefits: str | None = None
    benefit_bonus: bool = False
    benefit_travel_allowance: bool = False
    benefit_pension: bool = False
    benefit_training_budget: bool = False
    benefit_lease_car: bool = False
    benefit_shift_allowance: bool = False
    vacation_days: int | None = None

    vacancy_url: str
    published_at: str | None = None

    content_hash: str
    classification_status: ClassificationStatus = "pending"
    excluded_reason: str | None = None
    """The keyword (or "ai: <reason>") that triggered automatic exclusion,
    when classification_status is 'excluded' - null otherwise."""
    ai_reason: str | None = None
    """Gemini's explanation for a classification_status = 'ai_classified'
    functiegroep pick - null otherwise."""

    benefits_detail: dict[str, dict] = Field(default_factory=dict)
    """Rich arbeidsvoorwaarden model, keyed by canonical benefit key (see
    benefits_taxonomy.ALL_BENEFIT_KEYS). A key absent from this dict means
    "not mentioned" - never conflated with an explicit "offered": false.
    See benefits_classify.classify_benefits_v2 for the entry shape. The
    legacy benefit_* booleans + vacation_days above are derived from this
    automatically (benefits_classify.legacy_benefits_from_v2) and kept in
    sync - both always reflect the same underlying detection."""

    raw_data: dict[str, Any] = Field(default_factory=dict)


class ScrapeRunResult(BaseModel):
    company_id: str
    scraper_name: str
    status: Literal["running", "success", "failed", "partial"]
    vacancies_found: int = 0
    vacancies_created: int = 0
    vacancies_updated: int = 0
    vacancies_closed: int = 0
    errors_count: int = 0
    error_log: list[str] = Field(default_factory=list)
