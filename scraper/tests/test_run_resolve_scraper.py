import pytest

from scraper.run import resolve_scraper
from scraper.sites.generic import GenericScraper
from scraper.sites.zeppelin import ZeppelinScraper


def test_resolve_scraper_uses_dedicated_class_for_known_slug():
    company = {"slug": "zeppelin-cat", "careers_url": "https://www.zeppelin-cat.nl/nl/werken-bij/vacatures"}
    scraper = resolve_scraper(company)
    assert isinstance(scraper, ZeppelinScraper)


def test_resolve_scraper_falls_back_to_generic_for_unknown_slug():
    company = {"slug": "nieuw-bedrijf", "careers_url": "https://nieuw-bedrijf.nl/vacatures"}
    scraper = resolve_scraper(company)
    assert isinstance(scraper, GenericScraper)
    assert scraper.company_slug == "nieuw-bedrijf"
    assert scraper.base_url == "https://nieuw-bedrijf.nl/vacatures"
    assert scraper.name == "generic_nieuw_bedrijf"


def test_resolve_scraper_raises_without_careers_url_and_no_dedicated_scraper():
    company = {"slug": "nieuw-bedrijf", "careers_url": None}
    with pytest.raises(RuntimeError, match="no careers_url"):
        resolve_scraper(company)
