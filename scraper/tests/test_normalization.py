from scraper.normalization import TitleNormalizer, normalize_text


def test_normalize_text_strips_accents_and_punctuation():
    assert normalize_text("Service-Coördinator!") == "service coordinator"
    assert normalize_text("  Werkplaats,Monteur  ") == "werkplaats monteur"


def test_exact_alias_match():
    result = TitleNormalizer().normalize("Leerling Monteur")
    assert result.job_family_name == "Monteur in opleiding"
    assert result.method == "alias_exact"


def test_contains_match_with_extra_words():
    result = TitleNormalizer().normalize("Servicemonteur Buitendienst - Regio Zuid")
    assert result.job_family_name == "Servicemonteur buitendienst"
    assert result.method == "alias_contains"


def test_bbl_variant_with_hyphen():
    result = TitleNormalizer().normalize("BBL-Monteur Caterpillar Almere")
    assert result.job_family_name == "Monteur in opleiding"


def test_field_service_engineer_english_alias():
    result = TitleNormalizer().normalize("Field Service Engineer (fulltime)")
    assert result.job_family_name == "Servicemonteur buitendienst"


def test_longest_alias_wins_over_generic_substring():
    # "servicemonteur" is a substring of "servicemonteur buitendienst";
    # the more specific alias must win.
    result = TitleNormalizer().normalize("Servicemonteur Buitendienst")
    assert result.job_family_name == "Servicemonteur buitendienst"


def test_unmatched_title_returns_unmatched_not_a_guess():
    result = TitleNormalizer().normalize("Financieel Administratief Medewerker")
    assert result.job_family_name is None
    assert result.job_family_id is None
    assert result.method == "unmatched"


def test_word_boundary_prevents_false_partial_match():
    # "voorman" alone should not match "meewerkend voorman" or vice versa
    # incorrectly bleed into unrelated words containing the same letters.
    result = TitleNormalizer().normalize("Voorman Techniek")
    assert result.job_family_name == "Voorman techniek"


def test_custom_aliases_and_job_family_ids_are_used():
    normalizer = TitleNormalizer(
        aliases={"Testfamilie": ["testtitel"]},
        job_family_ids={"Testfamilie": "abc-123"},
    )
    result = normalizer.normalize("Testtitel")
    assert result.job_family_id == "abc-123"
    assert result.job_family_name == "Testfamilie"
