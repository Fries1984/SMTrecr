"""Base class every site-specific scraper extends.

Responsibilities shared by all scrapers:
- polite rate limiting (max 1 request/second by default, configurable)
- a single retry-free GET with error logging that never raises out of `run()`
- link de-duplication
- turning a list of detail-page URLs into ScrapedVacancy records while
  isolating failures per-URL, so one broken page never aborts the run
- an opt-in Playwright fetch (`fetch_rendered`) for the minority of sites
  that load their vacancy list via JavaScript - per the project's
  guideline, this is used only where a plain GET isn't enough, not as the
  default for every site
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod

import requests

from .config import CONFIG, ScraperConfig
from .models import ScrapedVacancy

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    name: str
    """Short machine name, stored as scrape_runs.scraper_name."""

    company_slug: str
    """Matches companies.slug for the company this scraper collects."""

    base_url: str

    def __init__(self, config: ScraperConfig | None = None) -> None:
        self.config = config or CONFIG
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.config.user_agent})
        self._last_request_at: float | None = None
        self.errors: list[str] = []

    # -- HTTP -----------------------------------------------------------
    def _throttle(self) -> None:
        if self._last_request_at is not None:
            elapsed = time.monotonic() - self._last_request_at
            remaining = self.config.request_delay_seconds - elapsed
            if remaining > 0:
                time.sleep(remaining)
        self._last_request_at = time.monotonic()

    def fetch(self, url: str) -> requests.Response | None:
        """GET a URL, respecting the configured delay. Returns None (and
        logs) on any network/HTTP error instead of raising, so callers can
        skip the page and keep going."""
        self._throttle()
        try:
            response = self.session.get(url, timeout=self.config.timeout_seconds)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            self.log_error(f"GET {url} failed: {exc}")
            return None

    def log_error(self, message: str) -> None:
        logger.error("[%s] %s", self.name, message)
        self.errors.append(message)

    def fetch_rendered(self, url: str) -> str | None:
        """GET a URL through a headless browser and return the fully
        JavaScript-rendered HTML, respecting the same request delay as
        `fetch()`. Only for sites whose vacancy list/detail is populated by
        client-side JS - a plain `fetch()` returns the pre-render HTML,
        which is enough for the large majority of sites and much cheaper,
        so this is deliberately not the default path.

        Returns None (and logs) on any failure, including Playwright not
        being installed - callers should treat that the same as a failed
        plain fetch and move on rather than crash the run.
        """
        self._throttle()
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.log_error(
                "fetch_rendered() needs Playwright; run "
                "`playwright install chromium` in the scraper's venv."
            )
            return None

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                try:
                    page = browser.new_page(user_agent=self.config.user_agent)
                    # "networkidle" never fires on sites with persistent
                    # background polling (analytics beacons, consent-manager
                    # scripts, etc.) - seen in practice on a Hays-powered
                    # microsite that otherwise renders its job content within
                    # a second of the load event. "load" plus a short settle
                    # wait is enough for client-side widgets to populate and
                    # doesn't hang on unrelated network chatter.
                    page.goto(
                        url,
                        wait_until="load",
                        timeout=self.config.timeout_seconds * 1000,
                    )
                    page.wait_for_timeout(2000)
                    return page.content()
                finally:
                    browser.close()
        except Exception as exc:  # noqa: BLE001 - never let a render crash the run
            self.log_error(f"Rendered GET {url} failed: {exc}")
            return None

    # -- Site-specific hooks ---------------------------------------------
    @abstractmethod
    def collect_links(self) -> list[str]:
        """Walk pagination and return every vacancy detail-page URL found."""

    @abstractmethod
    def parse_detail(self, url: str, html: str) -> ScrapedVacancy | None:
        """Parse a single detail page. Return None to skip a page that
        turns out not to be a real vacancy."""

    # -- Orchestration -----------------------------------------------------
    def run(self) -> list[ScrapedVacancy]:
        try:
            links = self.collect_links()
        except Exception as exc:  # noqa: BLE001 - must never crash a run
            self.log_error(f"collect_links failed: {exc}")
            return []

        unique_links = list(dict.fromkeys(links))
        logger.info(
            "[%s] collected %d unique links (%d raw)",
            self.name,
            len(unique_links),
            len(links),
        )

        results: list[ScrapedVacancy] = []
        for url in unique_links:
            response = self.fetch(url)
            if response is None:
                continue
            try:
                vacancy = self.parse_detail(url, response.text)
            except Exception as exc:  # noqa: BLE001 - isolate per-page failures
                self.log_error(f"parse_detail failed for {url}: {exc}")
                continue
            if vacancy is not None:
                results.append(vacancy)

        return results
