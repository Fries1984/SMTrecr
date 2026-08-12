from scraper.benefits_classify import (
    classify_benefits,
    classify_benefits_v2,
    legacy_benefits_from_v2,
)


def test_no_text_returns_all_false():
    result = classify_benefits(None, None, None)
    assert result.benefit_bonus is False
    assert result.benefit_travel_allowance is False
    assert result.benefit_pension is False
    assert result.benefit_training_budget is False
    assert result.benefit_lease_car is False
    assert result.benefit_shift_allowance is False
    assert result.vacation_days is None


def test_detects_bonus_and_thirteenth_month():
    result = classify_benefits("Je krijgt een mooie bonusregeling en een 13e maand.")
    assert result.benefit_bonus is True
    assert result.benefit_travel_allowance is False


def test_detects_travel_allowance():
    result = classify_benefits(None, "Reiskostenvergoeding van €0,23 per kilometer.", None)
    assert result.benefit_travel_allowance is True


def test_detects_pension():
    result = classify_benefits("Een goede pensioenregeling via ABN Amro Pensioenfonds.")
    assert result.benefit_pension is True


def test_detects_training_budget():
    result = classify_benefits("Volop opleidingsmogelijkheden en persoonlijke ontwikkeling.")
    assert result.benefit_training_budget is True


def test_detects_lease_car():
    result = classify_benefits("Voor deze functie krijg je een leaseauto.")
    assert result.benefit_lease_car is True


def test_detects_shift_allowance():
    result = classify_benefits("Bij ploegendienst geldt een ploegentoeslag.")
    assert result.benefit_shift_allowance is True


def test_extracts_plausible_vacation_days():
    result = classify_benefits("Je hebt 27 vakantiedagen op basis van een fulltime dienstverband.")
    assert result.vacation_days == 27


def test_ignores_implausible_vacation_days_number():
    result = classify_benefits("Bereikbaar via telefoonnummer 0800 vakantiedagen informatielijn.")
    assert result.vacation_days is None


def test_combines_multiple_text_fields():
    result = classify_benefits(
        "Reizen naar klanten door heel Nederland.",
        "Rijbewijs B vereist.",
        "Bonus, pensioenregeling en 25 vakantiedagen.",
    )
    assert result.benefit_bonus is True
    assert result.benefit_pension is True
    assert result.vacation_days == 25
    assert result.benefit_travel_allowance is False


# -- classify_benefits_v2: rich model (tri-state, confidence, negation) --


def test_v2_absent_key_means_not_mentioned():
    result = classify_benefits_v2("Een vacature zonder verdere arbeidsvoorwaarden.")
    assert "company_vehicle" not in result


def test_v2_negation_is_not_offered_not_absent():
    result = classify_benefits_v2("Er is geen auto van de zaak beschikbaar voor deze functie.")
    assert result["company_vehicle"]["offered"] is False
    assert result["company_vehicle"]["detection_method"] == "regex"


def test_v2_service_vehicle_synonyms_map_to_same_key():
    for text in (
        "Je rijdt met een bus van de zaak naar de klant.",
        "Je krijgt een eigen servicewagen.",
        "De vacature vermeldt een volledig uitgeruste bedrijfsbus.",
    ):
        result = classify_benefits_v2(text)
        assert "company_vehicle" in result, text
        assert result["company_vehicle"]["offered"] is True


def test_v2_signing_bonus_extracts_amount():
    result = classify_benefits_v2("Er is een tekenbonus van €2.500 bij indiensttreding.")
    assert result["signing_bonus"]["offered"] is True
    assert result["signing_bonus"]["amount"] == 2500.0


def test_v2_vacation_days_extracts_count():
    result = classify_benefits_v2("Je hebt 25 vakantiedagen op basis van fulltime.")
    assert result["vacation_days"]["offered"] is True
    assert result["vacation_days"]["days"] == 25


def test_v2_cao_recognition_extracts_name():
    result = classify_benefits_v2("Wij vallen onder de CAO Metaal & Techniek.")
    assert result["collective_labour_agreement"]["offered"] is True
    assert result["collective_labour_agreement"]["name"] == "Metaal & Techniek"


def test_v2_conflicting_when_both_positive_and_negated_mentions():
    result = classify_benefits_v2(
        "Standaard is er een auto van de zaak. Voor deze rol geldt: geen auto van de zaak."
    )
    assert result["company_vehicle"]["conflicting"] is True


def test_v2_negation_scoped_to_same_sentence():
    """A negation in an earlier, clearly separate sentence must not
    silently flip a later genuine positive to False - the safe outcome is
    keeping offered=True while flagging conflicting=True so a mixed case
    ("no car for office staff, but yes for this role") surfaces on
    /controle for a human to read in context, instead of either silently
    winning."""
    result = classify_benefits_v2(
        "Voor kantoorpersoneel is er geen leaseauto. Voor deze functie krijg je wel een bedrijfsauto."
    )
    assert result["company_vehicle"]["offered"] is True
    assert result["company_vehicle"]["conflicting"] is True


def test_legacy_mapping_matches_v2_output():
    detail = classify_benefits_v2(
        "Bonus, pensioenregeling, leaseauto en 25 vakantiedagen. Ploegentoeslag van toepassing."
    )
    legacy = legacy_benefits_from_v2(detail)
    assert legacy.benefit_bonus is True
    assert legacy.benefit_pension is True
    assert legacy.benefit_lease_car is True  # maps from company_vehicle
    assert legacy.benefit_shift_allowance is True
    assert legacy.vacation_days == 25
