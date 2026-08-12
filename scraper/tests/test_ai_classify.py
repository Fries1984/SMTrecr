import json
from unittest.mock import MagicMock, patch

import pytest

from scraper.ai_classify import (
    classify_with_ai,
    determine_salary_period_with_ai,
    extract_location_with_ai,
    suggest_benefits_with_ai,
)
from scraper.config import ScraperConfig


@pytest.fixture(autouse=True)
def _no_real_throttling():
    # ai_classify._call_gemini rate-limits real requests to stay under
    # Gemini's free-tier quota (see _MIN_REQUEST_INTERVAL_SECONDS) - a
    # module-level timestamp that persists across calls within the same
    # process. Left un-mocked, every mocked test in this file would still
    # pay that ~4.5s wait against the *previous* test's timestamp, turning
    # a sub-second suite into a minutes-long one for no real throttling
    # benefit (nothing here makes a real network call).
    with patch("scraper.ai_classify.time.sleep"):
        yield


JOB_FAMILIES = [
    "Monteur in opleiding",
    "Werkplaatsmonteur",
    "Servicemonteur buitendienst",
    "Werkvoorbereider",
    "Partsmedewerker",
]


def make_config(api_key: str | None = "test-key") -> ScraperConfig:
    return ScraperConfig(
        supabase_url=None,
        supabase_service_role_key=None,
        request_delay_seconds=0.0,
        user_agent="test-agent",
        timeout_seconds=5.0,
        log_level="INFO",
        gemini_api_key=api_key,
    )


def make_gemini_json_response(payload: dict) -> MagicMock:
    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]
    }
    return response


def make_gemini_response(decision: str, reason: str, family_name: str | None = None) -> MagicMock:
    return make_gemini_json_response(
        {"decision": decision, "reason": reason, "family_name": family_name}
    )


def test_returns_none_without_api_key():
    with patch("scraper.ai_classify.requests.post") as mock_post:
        result = classify_with_ai(
            "Servicemonteur", "beschrijving", JOB_FAMILIES, config=make_config(api_key=None)
        )
    assert result is None
    mock_post.assert_not_called()


def test_parses_family_decision():
    response = make_gemini_response(
        "family", "Past bij servicemonteur werk.", "Servicemonteur buitendienst"
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai(
            "Field Service Engineer", None, JOB_FAMILIES, config=make_config()
        )
    assert result is not None
    assert result.decision == "family"
    assert result.family_name == "Servicemonteur buitendienst"
    assert result.reason


def test_parses_excluded_decision():
    response = make_gemini_response("excluded", "Dit is een IT-functie, geen dealerfunctie.")
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai(
            "IT Workplace Support Engineer", None, JOB_FAMILIES, config=make_config()
        )
    assert result is not None
    assert result.decision == "excluded"
    assert result.family_name is None
    assert result.reason


def test_unknown_decision_returns_none():
    response = make_gemini_response("unknown", "Onduidelijk wat deze functie inhoudt.")
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai("???", None, JOB_FAMILIES, config=make_config())
    assert result is None


def test_rejects_hallucinated_family_name():
    # The model must only ever pick from the exact list it was given -
    # never trust free-text back from an LLM as if it were validated data.
    response = make_gemini_response("family", "Lijkt op een lasser.", "Lasser")
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai("Lasser", None, JOB_FAMILIES, config=make_config())
    assert result is None


def test_network_error_returns_none_not_raises():
    with patch("scraper.ai_classify.requests.post", side_effect=ConnectionError("boom")):
        result = classify_with_ai("Servicemonteur", None, JOB_FAMILIES, config=make_config())
    assert result is None


def test_malformed_response_returns_none_not_raises():
    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"candidates": []}
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai("Servicemonteur", None, JOB_FAMILIES, config=make_config())
    assert result is None


def test_http_error_status_returns_none_not_raises():
    response = MagicMock()
    response.raise_for_status.side_effect = Exception("500 server error")
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai("Servicemonteur", None, JOB_FAMILIES, config=make_config())
    assert result is None


def test_family_decision_without_reason_returns_none():
    response = make_gemini_response("family", "", "Werkplaatsmonteur")
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = classify_with_ai("Monteur", None, JOB_FAMILIES, config=make_config())
    assert result is None


# -- extract_location_with_ai -----------------------------------------------


def test_location_parses_found_decision():
    response = make_gemini_json_response(
        {"decision": "found", "location": "Almere", "reason": "Genoemd in de omschrijving."}
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = extract_location_with_ai(
            "Servicemonteur", "Standplaats is ons kantoor in Almere.", config=make_config()
        )
    assert result is not None
    assert result.location == "Almere"
    assert result.reason


def test_location_unknown_decision_returns_none():
    response = make_gemini_json_response(
        {"decision": "unknown", "location": None, "reason": "Geen plaatsnaam gevonden."}
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = extract_location_with_ai("Servicemonteur", "Werk door heel Nederland.", config=make_config())
    assert result is None


def test_location_empty_string_treated_as_no_answer():
    response = make_gemini_json_response({"decision": "found", "location": "", "reason": "x"})
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = extract_location_with_ai("Servicemonteur", "tekst", config=make_config())
    assert result is None


# -- determine_salary_period_with_ai -----------------------------------------


def test_salary_period_parses_period_decision():
    response = make_gemini_json_response(
        {"decision": "period", "period": "year", "reason": "Bedrag past bij een jaarsalaris."}
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = determine_salary_period_with_ai(
            "Salaris tussen 45000 en 55000", 45000, 55000, config=make_config()
        )
    assert result is not None
    assert result.period == "year"
    assert result.reason


def test_salary_period_unknown_decision_returns_none():
    response = make_gemini_json_response(
        {"decision": "unknown", "period": None, "reason": "Geen aanwijzing voor periode."}
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = determine_salary_period_with_ai("€3000", 3000, 3000, config=make_config())
    assert result is None


def test_salary_period_rejects_invalid_period_value():
    response = make_gemini_json_response(
        {"decision": "period", "period": "weekly", "reason": "Gok."}
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = determine_salary_period_with_ai("€3000", 3000, 3000, config=make_config())
    assert result is None


def test_salary_period_without_api_key_returns_none():
    with patch("scraper.ai_classify.requests.post") as mock_post:
        result = determine_salary_period_with_ai(
            "€3000", 3000, 3000, config=make_config(api_key=None)
        )
    assert result is None
    mock_post.assert_not_called()


# -- suggest_benefits_with_ai -------------------------------------------


def _benefit_payload(**overrides: tuple[str, str]) -> dict:
    base = {
        key: {"offered": "unknown", "reason": "Niets over gezegd."}
        for key in ("flexible_hours", "career_growth", "coaching", "profit_sharing", "adv_days")
    }
    for key, (offered, reason) in overrides.items():
        base[key] = {"offered": offered, "reason": reason}
    return base


def test_benefits_returns_only_yes_no_keys_not_unknown():
    response = make_gemini_json_response(
        _benefit_payload(
            flexible_hours=("yes", "Je bepaalt je eigen werktijden."),
            profit_sharing=("no", "Winstdeling wordt expliciet uitgesloten."),
        )
    )
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = suggest_benefits_with_ai("Monteur", "tekst", config=make_config())
    assert result is not None
    assert result["flexible_hours"]["offered"] is True
    assert result["flexible_hours"]["detection_method"] == "gemini"
    assert result["profit_sharing"]["offered"] is False
    assert "career_growth" not in result
    assert "coaching" not in result
    assert "adv_days" not in result


def test_benefits_all_unknown_returns_none():
    response = make_gemini_json_response(_benefit_payload())
    with patch("scraper.ai_classify.requests.post", return_value=response):
        result = suggest_benefits_with_ai("Monteur", "tekst", config=make_config())
    assert result is None


def test_benefits_without_api_key_returns_none():
    with patch("scraper.ai_classify.requests.post") as mock_post:
        result = suggest_benefits_with_ai("Monteur", "tekst", config=make_config(api_key=None))
    assert result is None
    mock_post.assert_not_called()
