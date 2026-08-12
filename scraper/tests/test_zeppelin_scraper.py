from pathlib import Path

from bs4 import BeautifulSoup

from scraper.sites.zeppelin import ZeppelinScraper

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_extract_listing_links_from_real_page():
    scraper = ZeppelinScraper()
    soup = BeautifulSoup(load_fixture("zeppelin_listing_page1.html"), "lxml")
    links = scraper._extract_listing_links(soup)

    assert len(links) == 12
    assert all(link.startswith("https://www.zeppelin-cat.nl/nl/werken-bij/vacatures/") for link in links)
    assert len(links) == len(set(links))  # no duplicates within a single page


def test_pagination_detected_on_first_two_pages():
    scraper = ZeppelinScraper()
    page1 = BeautifulSoup(load_fixture("zeppelin_listing_page1.html"), "lxml")
    page2 = BeautifulSoup(load_fixture("zeppelin_listing_page2.html"), "lxml")
    page3 = BeautifulSoup(load_fixture("zeppelin_listing_page3.html"), "lxml")

    assert scraper._has_next_page(page1) is True
    assert scraper._has_next_page(page2) is True
    assert scraper._has_next_page(page3) is False


def test_parse_detail_hoofdmonteur():
    scraper = ZeppelinScraper()
    html = load_fixture("zeppelin_detail_hoofdmonteur.html")
    vacancy = scraper.parse_detail(
        "https://www.zeppelin-cat.nl/nl/werken-bij/vacatures/hoofdmonteur-caterpillar-duiven",
        html,
    )

    assert vacancy is not None
    assert vacancy.original_title == "Hoofdmonteur Caterpillar Duiven"
    assert vacancy.location == "Duiven"
    assert vacancy.province == "Gelderland"
    assert vacancy.hours_min == 40.0
    assert vacancy.hours_max == 40.0
    assert vacancy.education_level == "MBO"
    assert vacancy.external_id == "hoofdmonteur-caterpillar-duiven"
    assert "Hoofdmonteur" in vacancy.description
    assert vacancy.requirements is not None
    assert "€" in vacancy.salary_text
    # the finance-calculator widget elsewhere on the page must not leak in
    assert "xx.xxx" not in (vacancy.salary_text or "")


def test_parse_detail_leerling_monteur_hours_range_and_salary():
    scraper = ZeppelinScraper()
    html = load_fixture("zeppelin_detail_leerling_monteur.html")
    vacancy = scraper.parse_detail(
        "https://www.zeppelin-cat.nl/nl/werken-bij/vacatures/leerling-monteur-caterpillar-almere",
        html,
    )

    assert vacancy is not None
    assert vacancy.location == "Almere"
    assert vacancy.province == "Flevoland"
    assert vacancy.hours_min == 32.0
    assert vacancy.hours_max == 40.0
    assert "2662" in vacancy.salary_text


def test_parse_detail_missing_h1_returns_none():
    scraper = ZeppelinScraper()
    vacancy = scraper.parse_detail("https://example.com/broken", "<html><body>no heading</body></html>")
    assert vacancy is None


def test_extract_listing_links_deduplicated_by_run():
    # simulate the base scraper's own de-duplication using two identical pages
    scraper = ZeppelinScraper()
    soup1 = BeautifulSoup(load_fixture("zeppelin_listing_page1.html"), "lxml")
    links = scraper._extract_listing_links(soup1) * 2
    unique = list(dict.fromkeys(links))
    assert len(unique) == 12
