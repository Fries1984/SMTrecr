from scraper.models import ScrapedVacancy
from scraper.normalization import TitleNormalizer
from scraper.pipeline import build_vacancy_record


def make_scraped(**overrides) -> ScrapedVacancy:
    defaults = dict(
        external_id="ext-1",
        original_title="Servicemonteur Buitendienst",
        location="Almere",
        province="Flevoland",
        hours_min=32.0,
        hours_max=40.0,
        education_level="MBO",
        description="Je werkt zelfstandig en hebt 2 tot 5 jaar ervaring.",
        requirements="Je stelt zelfstandig diagnoses en hebt goed klantcontact.",
        benefits="Salaris tussen de € 3.000 en € 3.800 bruto per maand.",
        salary_text="Salaris tussen de € 3.000 en € 3.800 bruto per maand.",
        vacancy_url="https://example.com/vacature/1",
    )
    defaults.update(overrides)
    return ScrapedVacancy(**defaults)


def test_build_vacancy_record_auto_status_when_confident():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    record = build_vacancy_record("company-1", make_scraped(), normalizer, manual_rules=[])

    assert record.company_id == "company-1"
    assert record.job_family_id == "family-1"
    assert record.salary_min == 3000.0
    assert record.salary_max == 3800.0
    assert record.classification_status == "auto"
    assert record.content_hash


def test_build_vacancy_record_needs_review_when_family_unmatched():
    normalizer = TitleNormalizer()
    scraped = make_scraped(original_title="Onbekende Functietitel XYZ")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules=[])

    assert record.job_family_id is None
    assert record.classification_status == "needs_review"


def test_build_vacancy_record_needs_review_when_location_missing():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    scraped = make_scraped(location=None, province=None)
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules=[])

    assert record.classification_status == "needs_review"


def test_build_vacancy_record_manual_rule_overrides_family_and_status():
    normalizer = TitleNormalizer()
    manual_rules = [
        {
            "rule_type": "title_to_family",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "Servicemonteur Buitendienst",
            "is_active": True,
            "job_family_id": "manual-family-id",
            "job_family_name": "Servicemonteur buitendienst",
        }
    ]
    record = build_vacancy_record("company-1", make_scraped(), normalizer, manual_rules)

    assert record.job_family_id == "manual-family-id"
    assert record.classification_status == "manual"


def test_build_vacancy_record_excludes_corporate_support_title():
    # Real-world case (Hitachi via webmicrosites.hays.nl): "IT Workplace
    # Support Engineer" would otherwise be tagged "Technisch engineer" via
    # the bare "engineer" alias fallback - exclusion must run before that
    # and clear the family entirely rather than leave a wrong one.
    normalizer = TitleNormalizer()
    scraped = make_scraped(original_title="IT Workplace Support Engineer")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules=[])

    assert record.classification_status == "excluded"
    assert record.excluded_reason is not None
    assert record.job_family_id is None


def test_build_vacancy_record_manual_rule_overrides_exclusion():
    # A reviewer manually assigning a family to an otherwise-excluded title
    # must win - the keyword list is a default, not an unoverridable veto.
    normalizer = TitleNormalizer()
    manual_rules = [
        {
            "rule_type": "title_to_family",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "IT Workplace Support Engineer",
            "is_active": True,
            "job_family_id": "manual-family-id",
            "job_family_name": "Technisch engineer",
        }
    ]
    scraped = make_scraped(original_title="IT Workplace Support Engineer")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules)

    assert record.classification_status == "manual"
    assert record.job_family_id == "manual-family-id"
    assert record.excluded_reason is None


def test_build_vacancy_record_manual_exclude_rule():
    # A reviewer explicitly marking a title as "not relevant to SMT" via
    # /controle (e.g. something the keyword list/AI fallback both missed)
    # - status becomes 'excluded', not the generic 'manual', since the
    # whole point is that it shouldn't be shown anywhere.
    normalizer = TitleNormalizer(job_family_ids={"Werkplaatsmonteur": "family-1"})
    manual_rules = [
        {
            "rule_type": "exclude",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "Werkplaatsmonteur",
            "is_active": True,
        }
    ]
    scraped = make_scraped(original_title="Werkplaatsmonteur")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules)

    assert record.classification_status == "excluded"
    assert record.job_family_id is None
    assert record.excluded_reason is not None
    assert "manual" in record.excluded_reason


def test_build_vacancy_record_never_invents_salary():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    scraped = make_scraped(salary_text=None, benefits="Marktconform salaris.")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules=[])

    assert record.salary_published is False


def test_build_vacancy_record_manual_salary_override_replaces_parsed_amount():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    manual_rules = [
        {
            "rule_type": "salary_override",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "Servicemonteur Buitendienst",
            "is_active": True,
            "salary_min_override": 3300,
            "salary_max_override": 3900,
            "salary_period_override": "month",
            "salary_published_override": True,
        }
    ]
    record = build_vacancy_record("company-1", make_scraped(), normalizer, manual_rules)

    assert record.salary_min == 3300
    assert record.salary_max == 3900
    assert record.salary_min_fte == 3300
    assert record.classification_status == "manual"


def test_build_vacancy_record_populates_benefits_detail():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    scraped = make_scraped(
        description="Je krijgt een leaseauto en een goede pensioenregeling.",
    )
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules=[])

    assert record.benefits_detail["company_vehicle"]["offered"] is True
    assert record.benefits_detail["pension"]["offered"] is True
    assert record.benefit_lease_car is True  # legacy column stays in sync
    assert record.benefit_pension is True


def test_build_vacancy_record_benefit_override_rule_wins_over_regex():
    # A reviewer corrected a benefit detection via /controle and saved it as
    # a reusable rule - it must win over whatever the regex pass found (or
    # didn't find) for that specific key, same "human decision always wins"
    # contract as title_to_family/exclude/salary_override above.
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    manual_rules = [
        {
            "rule_type": "benefit_override",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "Servicemonteur Buitendienst",
            "is_active": True,
            "benefit_key": "company_vehicle",
            "benefit_override": {"offered": False, "source_text": None},
        }
    ]
    # The regex pass would otherwise detect company_vehicle=True here.
    scraped = make_scraped(description="Je krijgt een leaseauto.")
    record = build_vacancy_record("company-1", scraped, normalizer, manual_rules)

    assert record.benefits_detail["company_vehicle"]["offered"] is False
    assert record.benefits_detail["company_vehicle"]["detection_method"] == "manual"
    assert record.benefits_detail["company_vehicle"]["confidence"] == 1.0
    assert record.benefit_lease_car is False  # legacy column reflects the override too


def test_build_vacancy_record_manual_salary_override_can_clear_wrong_amount():
    normalizer = TitleNormalizer(job_family_ids={"Servicemonteur buitendienst": "family-1"})
    manual_rules = [
        {
            "rule_type": "salary_override",
            "match_field": "original_title",
            "match_operator": "equals",
            "match_value": "Servicemonteur Buitendienst",
            "is_active": True,
            "salary_published_override": False,
        }
    ]
    record = build_vacancy_record("company-1", make_scraped(), normalizer, manual_rules)

    assert record.salary_published is False
    assert record.salary_min is None
    assert record.classification_status == "manual"
    assert record.salary_min is None
    assert record.salary_max is None
