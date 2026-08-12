from unittest.mock import MagicMock, patch

from scraper.base_scraper import BaseScraper
from scraper.config import ScraperConfig
from scraper.models import ScrapedVacancy


class _StubScraper(BaseScraper):
    name = "stub"
    company_slug = "stub"
    base_url = "https://example.nl/vacatures"

    def collect_links(self) -> list[str]:
        return []

    def parse_detail(self, url: str, html: str) -> ScrapedVacancy | None:
        return None


def make_scraper() -> _StubScraper:
    config = ScraperConfig(
        supabase_url=None,
        supabase_service_role_key=None,
        request_delay_seconds=0.0,
        user_agent="test-agent",
        timeout_seconds=5.0,
        log_level="INFO",
    )
    return _StubScraper(config)


def test_fetch_rendered_logs_and_returns_none_when_playwright_missing():
    scraper = make_scraper()
    with patch.dict("sys.modules", {"playwright.sync_api": None}):
        result = scraper.fetch_rendered("https://example.nl/vacatures")

    assert result is None
    assert len(scraper.errors) == 1
    assert "playwright" in scraper.errors[0].lower()


def test_fetch_rendered_returns_page_content_on_success():
    scraper = make_scraper()

    mock_page = MagicMock()
    mock_page.content.return_value = "<html>rendered</html>"
    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page
    mock_chromium = MagicMock()
    mock_chromium.launch.return_value = mock_browser
    mock_playwright_ctx = MagicMock()
    mock_playwright_ctx.__enter__.return_value.chromium = mock_chromium

    with patch("playwright.sync_api.sync_playwright", return_value=mock_playwright_ctx):
        result = scraper.fetch_rendered("https://example.nl/vacatures")

    assert result == "<html>rendered</html>"
    assert scraper.errors == []
    mock_browser.close.assert_called_once()


def test_fetch_rendered_logs_and_returns_none_on_navigation_failure():
    scraper = make_scraper()

    mock_browser = MagicMock()
    mock_browser.new_page.side_effect = RuntimeError("boom")
    mock_chromium = MagicMock()
    mock_chromium.launch.return_value = mock_browser
    mock_playwright_ctx = MagicMock()
    mock_playwright_ctx.__enter__.return_value.chromium = mock_chromium

    with patch("playwright.sync_api.sync_playwright", return_value=mock_playwright_ctx):
        result = scraper.fetch_rendered("https://example.nl/vacatures")

    assert result is None
    assert len(scraper.errors) == 1
    mock_browser.close.assert_called_once()
