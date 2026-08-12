"""Scraper for https://www.zeppelin-cat.nl/nl/werken-bij/vacatures/

Zeppelin runs on Concrete5. The overview page is server-rendered and paginated
via a `ccm_paging_p` query parameter; detail pages are plain server-rendered
HTML with no embedded JobPosting structured data, so everything is read from
the markup directly. Verified against the live site's actual DOM structure.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from ..base_scraper import BaseScraper
from ..location import province_for_city
from ..models import ScrapedVacancy

MAX_LISTING_PAGES = 25


def _parse_hours_range(text: str | None) -> tuple[float | None, float | None]:
    if not text:
        return None, None
    numbers = re.findall(r"\d+(?:[.,]\d+)?", text)
    values = [float(n.replace(",", ".")) for n in numbers]
    if not values:
        return None, None
    if len(values) == 1:
        return values[0], values[0]
    return min(values), max(values)


class ZeppelinScraper(BaseScraper):
    name = "zeppelin_cat"
    company_slug = "zeppelin-cat"
    base_url = "https://www.zeppelin-cat.nl/nl/werken-bij/vacatures"

    # -- listing / pagination --------------------------------------------
    def collect_links(self) -> list[str]:
        links: list[str] = []
        page = 1
        while page <= MAX_LISTING_PAGES:
            url = self.base_url if page == 1 else f"{self.base_url}?ccm_paging_p={page}"
            response = self.fetch(url)
            if response is None:
                break

            soup = BeautifulSoup(response.text, "lxml")
            page_links = self._extract_listing_links(soup)
            if not page_links:
                break
            links.extend(page_links)

            if not self._has_next_page(soup):
                break
            page += 1

        return links

    @staticmethod
    def _extract_listing_links(soup: BeautifulSoup) -> list[str]:
        links: list[str] = []
        for entry in soup.select("div.ccm-block-page-list-page-entry"):
            anchor = entry.select_one("a.ccm-block-page-list-read-more") or entry.select_one(
                "a.stretched-link"
            )
            href = anchor.get("href") if anchor else None
            if not href:
                continue
            if href.startswith("/"):
                href = "https://www.zeppelin-cat.nl" + href
            links.append(href)
        return links

    @staticmethod
    def _has_next_page(soup: BeautifulSoup) -> bool:
        for li in soup.select("ul.pagination li.page-item"):
            classes = li.get("class", [])
            if "next" in classes:
                return "disabled" not in classes and li.find("a") is not None
        return False

    # -- detail page --------------------------------------------------------
    def parse_detail(self, url: str, html: str) -> ScrapedVacancy | None:
        soup = BeautifulSoup(html, "lxml")

        title_tag = soup.find("h1")
        if title_tag is None:
            self.log_error(f"no <h1> title found on {url}, skipping")
            return None
        title = title_tag.get_text(strip=True)

        badges = self._parse_badges(soup)
        location = badges.get("map-pin")
        hours_text = badges.get("eta")
        education_level = badges.get("toolbox")
        hours_min, hours_max = _parse_hours_range(hours_text)

        description = self._section_text(soup, "Functieomschrijving")
        requirements = self._section_text(soup, "Profiel")
        benefits = self._section_text(soup, "Wat bieden wij je")
        salary_text = self._extract_salary_sentence(soup)

        external_id = url.rstrip("/").split("/")[-1]

        return ScrapedVacancy(
            external_id=external_id,
            original_title=title,
            location=location,
            province=province_for_city(location),
            hours_text=hours_text,
            hours_min=hours_min,
            hours_max=hours_max,
            education_level=education_level,
            description=description,
            requirements=requirements,
            benefits=benefits,
            salary_text=salary_text,
            vacancy_url=url,
            raw_data={"badges": badges},
        )

    @staticmethod
    def _parse_badges(soup: BeautifulSoup) -> dict[str, str]:
        badges: dict[str, str] = {}
        container = soup.find("div", class_="vacancy__badges")
        if container is None:
            return badges
        for span in container.find_all("span", class_="theme-badge"):
            use = span.find("use")
            icon = ""
            if use is not None:
                href = use.get("href") or use.get("xlink:href") or ""
                icon = href.split("/")[-1].replace(".svg#icon", "").replace(".svg", "")
            text = span.get_text(" ", strip=True)
            if icon and text:
                badges[icon] = text
        return badges

    @staticmethod
    def _section_text(soup: BeautifulSoup, heading_text: str) -> str | None:
        heading: Tag | None = None
        for tag in soup.find_all(["h2", "h3"]):
            if heading_text.lower() in tag.get_text(strip=True).lower():
                heading = tag
                break
        if heading is None:
            return None

        parts = [
            sib.get_text(" ", strip=True)
            for sib in heading.find_next_siblings()
            if isinstance(sib, Tag)
        ]
        text = "\n".join(p for p in parts if p)
        return text or None

    @staticmethod
    def _extract_salary_sentence(soup: BeautifulSoup) -> str | None:
        # Scoped to the actual vacancy body (vacancy__content sections) so an
        # unrelated finance-calculator widget elsewhere on the page (a Euro
        # loan/lease calculator shown on every vehicle-related page) never
        # gets mistaken for a published salary.
        candidates = []
        for content in soup.find_all("div", class_="vacancy__content"):
            for tag in content.find_all(["li", "p"]):
                text = tag.get_text(" ", strip=True)
                if "€" in text:
                    candidates.append(text)
        return " ".join(candidates) if candidates else None
