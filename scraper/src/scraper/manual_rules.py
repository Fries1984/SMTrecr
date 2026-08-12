"""Applies manually-saved corrections (public.manual_classification_rules)
on top of the automatic normalization result.

This is what makes a /controle correction "reusable": once a reviewer saves
a rule, every future scrape run re-applies it automatically before writing
to the database.
"""
from __future__ import annotations

from .models import ParsedSalary, ScrapedVacancy, TitleNormalization
from .salary import to_month_fte


def _field_value(
    rule: dict,
    scraped: ScrapedVacancy,
    normalized_title: str | None,
    company_id: str,
) -> str:
    values = {
        "original_title": scraped.original_title,
        "normalized_title": normalized_title or "",
        "vacancy_url": scraped.vacancy_url,
        "company_id": company_id,
    }
    return values.get(rule["match_field"], "") or ""


def _rule_matches(
    rule: dict,
    scraped: ScrapedVacancy,
    normalized_title: str | None,
    company_id: str,
) -> bool:
    field_value = _field_value(rule, scraped, normalized_title, company_id).strip().lower()
    match_value = (rule.get("match_value") or "").strip().lower()
    operator = rule.get("match_operator", "equals")

    if operator == "equals":
        return field_value == match_value
    if operator == "contains":
        return match_value in field_value
    if operator == "starts_with":
        return field_value.startswith(match_value)
    return False


def apply_manual_rules(
    scraped: ScrapedVacancy,
    normalization: TitleNormalization,
    rules: list[dict],
    company_id: str,
) -> tuple[ScrapedVacancy, TitleNormalization, ParsedSalary | None, bool, bool]:
    """Returns the (possibly overridden) scraped/normalization values, an
    optional salary override (takes priority over the parsed salary_text
    when present), whether any manual rule matched - so callers can mark
    the record's classification_status as 'manual' - and whether an
    "exclude" rule specifically matched (a human explicitly marked this
    title as not relevant to SMT via /controle - takes priority over
    'manual' too, since the point is this vacancy shouldn't be shown at
    all, not just be confidently classified). A stored 'seniority_override'
    rule (from before senioriteit was removed as a concept) is simply
    ignored - it still counts toward `applied`, it just no longer changes
    anything."""
    applied = False
    excluded = False
    salary_override: ParsedSalary | None = None
    for rule in rules:
        if not rule.get("is_active", True):
            continue
        if not _rule_matches(rule, scraped, normalization.job_family_name, company_id):
            continue

        rule_type = rule.get("rule_type")
        applied = True

        if rule_type == "exclude":
            excluded = True
        elif rule_type == "title_to_family" and rule.get("job_family_id"):
            normalization = TitleNormalization(
                normalized_title=rule.get("job_family_name") or normalization.normalized_title,
                job_family_id=rule["job_family_id"],
                job_family_name=rule.get("job_family_name"),
                matched_alias=None,
                method="manual_rule",
            )
        elif rule_type == "location_override":
            scraped = scraped.model_copy(
                update={
                    "location": rule.get("location_override") or scraped.location,
                    "province": rule.get("province_override") or scraped.province,
                }
            )
        elif rule_type == "salary_override":
            if rule.get("salary_published_override") is False:
                salary_override = ParsedSalary(salary_published=False)
            else:
                period = rule.get("salary_period_override")
                salary_min = rule.get("salary_min_override")
                salary_max = rule.get("salary_max_override")
                salary_override = ParsedSalary(
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_period=period,
                    salary_min_fte=to_month_fte(salary_min, period)
                    if salary_min is not None and period
                    else None,
                    salary_max_fte=to_month_fte(salary_max, period)
                    if salary_max is not None and period
                    else None,
                    salary_text=scraped.salary_text,
                    salary_published=True,
                )

    return scraped, normalization, salary_override, applied, excluded


def apply_benefit_overrides(
    benefits_detail: dict[str, dict],
    scraped: ScrapedVacancy,
    normalized_title: str | None,
    rules: list[dict],
    company_id: str,
) -> dict[str, dict]:
    """Applies every matching rule_type='benefit_override' rule on top of a
    classify_benefits_v2() result. Runs as a separate pass from
    apply_manual_rules() above because benefit detection only happens after
    normalization/title rules are resolved (see pipeline.py) - the rule
    matching itself (_rule_matches) is identical/shared. Always forces
    detection_method="manual" and confidence=1.0 on the overridden entry
    regardless of what's stored, so a stale or tampered rule row can never
    make a manual correction look like a lower-confidence automatic one."""
    result = dict(benefits_detail)
    for rule in rules:
        if not rule.get("is_active", True):
            continue
        if rule.get("rule_type") != "benefit_override":
            continue
        if not _rule_matches(rule, scraped, normalized_title, company_id):
            continue

        benefit_key = rule.get("benefit_key")
        override = rule.get("benefit_override")
        if not benefit_key or not isinstance(override, dict):
            continue

        result[benefit_key] = {**override, "detection_method": "manual", "confidence": 1.0}

    return result
