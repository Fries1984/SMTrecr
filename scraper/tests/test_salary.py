import pytest

from scraper.salary import parse_dutch_amount, parse_salary


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("3.500", 3500.0),
        ("3.500,50", 3500.50),
        ("20,50", 20.50),
        ("2662.00", 2662.00),
        ("4600", 4600.0),
    ],
)
def test_parse_dutch_amount(raw, expected):
    assert parse_dutch_amount(raw) == expected


def test_salary_range_per_month_two_euro_signs():
    result = parse_salary("Een salaris tussen de € 3.500 en € 4.600 bruto per maand.")
    assert result.salary_published is True
    assert result.salary_min == 3500.0
    assert result.salary_max == 4600.0
    assert result.salary_period == "month"
    assert result.salary_min_fte == 3500.0
    assert result.salary_max_fte == 4600.0
    assert result.salary_period_assumed is False


def test_salary_range_single_euro_sign_with_dash():
    result = parse_salary("Salaris €3.200 - €3.800 per maand, afhankelijk van ervaring.")
    assert result.salary_min == 3200.0
    assert result.salary_max == 3800.0
    assert result.salary_period == "month"


def test_single_amount_min_equals_max():
    result = parse_salary("Een startsalaris van €2662.00 bruto per maand op basis van 40 uur.")
    assert result.salary_min == 2662.0
    assert result.salary_max == 2662.0
    assert result.salary_period == "month"


def test_hourly_rate_converted_to_month_fte():
    result = parse_salary("Je verdient €20,50 per uur.")
    assert result.salary_period == "hour"
    assert result.salary_min == 20.50
    # 20.50 * 40 * 52 / 12 = 3553.33...
    assert result.salary_min_fte == pytest.approx(3553.33, abs=0.1)


def test_four_weeks_period_converted_to_month_fte():
    result = parse_salary("Salaris van €3.200 per vier weken.")
    assert result.salary_period == "four_weeks"
    # 3200 * 13 / 12 = 3466.67
    assert result.salary_min_fte == pytest.approx(3466.67, abs=0.1)


def test_yearly_period_converted_to_month_fte():
    result = parse_salary("Een jaarsalaris van €48.000 per jaar.")
    assert result.salary_period == "year"
    assert result.salary_min_fte == pytest.approx(4000.0, abs=0.1)


def test_no_salary_published_returns_no_amounts():
    result = parse_salary("Marktconform salaris, bespreekbaar tijdens het gesprek.")
    assert result.salary_published is False
    assert result.salary_min is None
    assert result.salary_max is None
    assert result.salary_period is None


def test_none_text_returns_not_published():
    result = parse_salary(None)
    assert result.salary_published is False


def test_range_with_dutch_round_amount_dash_suffix():
    # Real text from zeppelin-cat.nl: "€ 4.100,-" means "no cents", and the
    # trailing dash must not be mistaken for the range separator.
    result = parse_salary(
        "Een salaris tussen € 4.100,- en € 5.500,- bruto per maand op basis "
        "van een 40-urige werkweek gebaseerd op kennis en ervaring."
    )
    assert result.salary_min == 4100.0
    assert result.salary_max == 5500.0
    assert result.salary_period == "month"


def test_single_amount_with_round_amount_dash_suffix():
    result = parse_salary("Een salaris van € 3.200,- bruto per maand.")
    assert result.salary_min == 3200.0
    assert result.salary_max == 3200.0


def test_assumes_month_for_plausible_monthly_amount_without_stated_period():
    # No period keyword anywhere, but €3.500 is squarely in monthly-salary
    # territory - defaulted to "month", explicitly flagged as an assumption
    # rather than silently presented as a stated fact.
    result = parse_salary("Salaris €3.500, in overleg te bepalen.")
    assert result.salary_published is True
    assert result.salary_min == 3500.0
    assert result.salary_period == "month"
    assert result.salary_min_fte == 3500.0
    assert result.salary_period_assumed is True


def test_does_not_assume_month_for_amount_below_plausible_range():
    # €15 reads like an hourly rate, not a monthly salary - assuming month
    # here would be more likely wrong than useful, so it stays unset.
    result = parse_salary("Salaris €15, in overleg te bepalen.")
    assert result.salary_published is True
    assert result.salary_period is None
    assert result.salary_min_fte is None
    assert result.salary_period_assumed is False


def test_does_not_assume_month_for_amount_above_plausible_range():
    # €45.000 reads like an unlabeled yearly figure, not monthly.
    result = parse_salary("Salaris €45.000, in overleg te bepalen.")
    assert result.salary_published is True
    assert result.salary_period is None
    assert result.salary_min_fte is None
    assert result.salary_period_assumed is False


def test_never_assumes_a_period_when_one_is_already_stated():
    result = parse_salary("Salaris €20 per uur.")
    assert result.salary_period == "hour"
    assert result.salary_period_assumed is False


def test_recognizes_jaarsalaris_compound_word_as_year():
    # "jaarsalaris" (one word, no "per"/"op ... basis") is how Dutch
    # postings commonly phrase it - must not require the "per jaar" form.
    result = parse_salary("Een bruto jaarsalaris tussen €45.000 en €61.500.")
    assert result.salary_period == "year"
    assert result.salary_min_fte == pytest.approx(3750.0, abs=0.1)
    assert result.salary_max_fte == pytest.approx(5125.0, abs=0.1)


def test_picks_closest_period_over_a_distant_unrelated_one():
    # Real-world case (Hitachi via webmicrosites.hays.nl): the description
    # states a yearly salary range, then a second, unrelated monthly
    # allowance later in the same text. The period word right next to the
    # matched amount ("jaarsalaris") must win over "per maand", which
    # belongs to the other amount much further away - not simply whichever
    # period type happens to be checked first.
    text = (
        "Een bruto jaarsalaris tussen €45.000 en €61.500 (inclusief "
        "vakantiegeld en afhankelijk van ervaring) Een netto "
        "servicevergoeding van €100 per maand"
    )
    result = parse_salary(text)
    assert result.salary_period == "year"
    assert result.salary_min_fte == pytest.approx(3750.0, abs=0.1)
    assert result.salary_max_fte == pytest.approx(5125.0, abs=0.1)


def test_never_crashes_on_french_k_euro_notation():
    # Real-world case (careers.renewi.com, a French-language posting):
    # "30K€ et 33K€, en fonction de..." - the euro sign comes AFTER the
    # number here (a format we don't parse), and the comma right after the
    # second "€" used to be greedily matched as a standalone "amount" by
    # the euro-amount regex, crashing parse_dutch_amount on a lone ",".
    # Not recognizing this format is correct (never guess); crashing the
    # whole scrape run over it is not.
    text = (
        "Nous offrons un salaire annuel compris entre 30K€ et 33K€, "
        "en fonction de l'expérience et des qualifications."
    )
    result = parse_salary(text)
    assert result.salary_published is False
