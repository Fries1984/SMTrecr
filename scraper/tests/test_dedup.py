from datetime import datetime, timedelta, timezone

from scraper.dedup import (
    compute_content_hash,
    find_potential_duplicate_groups,
    should_close_vacancy,
)

NOW = datetime(2026, 8, 6, tzinfo=timezone.utc)


def test_content_hash_stable_for_identical_input():
    h1 = compute_content_hash("Monteur", "Omschrijving", "€3000 per maand")
    h2 = compute_content_hash("Monteur", "Omschrijving", "€3000 per maand")
    assert h1 == h2


def test_content_hash_case_and_whitespace_insensitive():
    h1 = compute_content_hash("Monteur", "Omschrijving", "€3000")
    h2 = compute_content_hash("  monteur  ", "OMSCHRIJVING", "€3000")
    assert h1 == h2


def test_content_hash_changes_when_salary_changes():
    h1 = compute_content_hash("Monteur", "Omschrijving", "€3000 per maand")
    h2 = compute_content_hash("Monteur", "Omschrijving", "€3500 per maand")
    assert h1 != h2


def test_content_hash_handles_missing_fields():
    h1 = compute_content_hash("Monteur", None, None)
    h2 = compute_content_hash("Monteur", None, None)
    assert h1 == h2


def test_should_not_close_without_prior_run():
    last_seen = NOW - timedelta(days=1)
    assert should_close_vacancy(last_seen, None) is False


def test_should_not_close_if_seen_after_previous_run_started():
    previous_run_started = NOW - timedelta(days=7)
    last_seen = NOW - timedelta(days=1)  # seen after the previous run started
    assert should_close_vacancy(last_seen, previous_run_started) is False


def test_should_close_if_missing_since_before_previous_run():
    previous_run_started = NOW - timedelta(days=7)
    last_seen = NOW - timedelta(days=10)  # already missing during previous run
    assert should_close_vacancy(last_seen, previous_run_started) is True


def test_find_potential_duplicate_groups_flags_same_content_different_url():
    vacancies = [
        {"id": "1", "company_id": "c1", "content_hash": "abc", "vacancy_url": "url-a"},
        {"id": "2", "company_id": "c1", "content_hash": "abc", "vacancy_url": "url-b"},
        {"id": "3", "company_id": "c1", "content_hash": "def", "vacancy_url": "url-c"},
    ]
    groups = find_potential_duplicate_groups(vacancies)
    assert groups == [["1", "2"]]


def test_find_potential_duplicate_groups_ignores_same_url_reseen():
    vacancies = [
        {"id": "1", "company_id": "c1", "content_hash": "abc", "vacancy_url": "url-a"},
    ]
    assert find_potential_duplicate_groups(vacancies) == []


def test_find_potential_duplicate_groups_scoped_per_company():
    vacancies = [
        {"id": "1", "company_id": "c1", "content_hash": "abc", "vacancy_url": "url-a"},
        {"id": "2", "company_id": "c2", "content_hash": "abc", "vacancy_url": "url-b"},
    ]
    assert find_potential_duplicate_groups(vacancies) == []
