"""Best-effort fallback scraper for any company added via the dashboard that
doesn't (yet) have a dedicated site-specific scraper class.

Strategy, in order of preference:
1. schema.org JobPosting structured data (`<script type="application/ld+json">`)
   on the detail page - the spec explicitly calls for using this when
   available, and it's the only reliably-generic way to read a vacancy since
   every site's HTML differs. Many Dutch ATS platforms (Recruitee, Personio,
   Homerun, Workable, ...) publish it.
2. Heuristics when a site publishes no structured data: <h1> as title, the
   <main>/<article> text as description, a €-sentence scan for salary, and a
   known-city match for location.

This is inherently less reliable than a hand-built scraper (see
sites/zeppelin.py for the gold-standard version), so it leans hard on the
classification pipeline's 'needs_review' status to surface anything it
couldn't confidently determine, rather than guessing.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag
from dateutil import parser as dateutil_parser

from ..base_scraper import BaseScraper
from ..config import ScraperConfig
from ..location import CITY_TO_PROVINCE, province_for_city
from ..models import ScrapedVacancy
from ..normalization import normalize_text

logger = logging.getLogger(__name__)

MAX_GENERIC_PAGES = 10
MIN_LINKS_BEFORE_JS_FALLBACK = 3

# A statically-fetched detail page with less description text than this is
# almost certainly a JS-populated shell (real postings run to hundreds of
# characters) rather than a genuinely terse vacancy - worth the extra
# Playwright round-trip to check.
MIN_DESCRIPTION_CHARS_BEFORE_JS_FALLBACK = 80

JOB_KEYWORDS = [
    "vacature",
    "vacatures",
    "job",
    "jobs",
    "career",
    "careers",
    "functie",
    "position",
    "opening",
]
# Deliberately NOT included: "werken-bij"/"werkenbij". In practice these
# match the careers *landing* page and any content/blog page nested under
# it (e.g. "/werken-bij-toyota/mee-met-een-servicemonteur/", a "day in the
# life" article, not a posting) far more often than they help find an
# actual vacancy that "vacature"/"vacatures" wouldn't already catch.

EXCLUDE_KEYWORDS = [
    "contact",
    "privacy",
    "cookie",
    "voorwaarden",
    "terms",
    "sitemap",
    "login",
    # Deliberately NOT "account" bare - "Accountmanager Used Worktools" (a
    # real Zeppelin CAT posting) contains it as a substring; a login/my
    # account page is specific enough to catch via "login" above without
    # that false-positive risk.
    "faq",
    "algemene-voorwaarden",
    # generic "about us / culture" sub-pages that commonly sit as URL
    # siblings of real vacancy pages under a "werken-bij" listing path
    "onze-mensen",
    "ons-werk",
    "onze-mentaliteit",
    "onze-cultuur",
    "over-ons",
    "geschiedenis",
    "missie",
    # Real-world case (careers.boels.com): an accessibility "skip to
    # content" link whose href happens to be the listing page's own URL
    # with the query string percent-encoded straight into the path
    # ("/vacatures%3FworkArea%3DTechniek#main-content") - a near-universal
    # a11y pattern, not specific to this one site - plus plain "back to the
    # overview" nav links ("Alle vacatures") that point at the bare listing
    # path and would otherwise slip past the self-link check.
    "skip naar content",
    "skip to content",
    "skip to main content",
    "naar de inhoud",
    "alle vacatures",
    "onze vacatures",
    "vacature overzicht",
    "terug naar vacatures",
    "bekijk alle vacatures",
    # Real-world case (careers.renewi.com/nl-nl/vacature-alert): a "sign up
    # for job alert emails" page - its own path contains "vacature", so it
    # matches the job keyword, but it is a subscription form, not a
    # posting. Common convention across many career sites.
    "vacature-alert",
    "job-alert",
    "job alert",
    # Real-world cases (kemp-groep.nl, vanwerven.nl): an "open sollicitatie"
    # page - apply speculatively, not tied to any specific role - has no
    # function/family/salary to classify, structurally different from a
    # real posting even though its own path/text contains "vacature"/
    # "vacatures". Common convention across Dutch career sites.
    "open sollicitatie",
]

_NEXT_LINK_TEXTS = {"volgende", "next", "verder", "»", "›", ">"}

# Real-world case (careers.boels.com): the listing page links back to
# itself with several different plain nav-link texts ("Vacatures",
# "Vacatures -", "Alle vacatures", "Onze vacatures") - substring-matching
# only "alle vacatures"/"onze vacatures" in EXCLUDE_KEYWORDS missed the
# bare "Vacatures"/"Vacatures -" variant, so it slipped through job-keyword
# matching and got treated as a distinct vacancy. Checked as an exact link
# text (like _NEXT_LINK_TEXTS above), never a haystack substring, since a
# real posting's title/link text is never *exactly* one of these.
_GENERIC_LISTING_LINK_TEXTS = {
    "vacatures",
    "vacatures -",
    "alle vacatures",
    "onze vacatures",
    "vacature overzicht",
}

_GENERIC_LISTING_TITLES = {
    "vacancies",
    "vacatures",
    "jobs",
    "careers",
    "werken bij",
    "open vacatures",
    "our vacancies",
    "job vacancies",
    "vacature overzicht",
    "onze vacatures",
    "alle vacatures",
    # Real-world case (vanwerven.nl/stage): a bare "Stage" title - an
    # internship category/index page, not one specific posting.
    "stage",
}

# Landing/intro page titles ("Kom werken bij <Company>", "Werken bij ons")
# are a prefix pattern, not a fixed phrase - checked separately from the
# exact-match set above.
_LANDING_PAGE_TITLE_PREFIXES = (
    "werken bij",
    "kom werken bij",
    "join our team",
    "working at",
    # Real-world case (kemp-groep.nl): "Kom stage lopen bij Kemp Groep!" -
    # a generic internship invite, not tied to any specific role.
    "kom stage lopen bij",
)


def _normalize_host(netloc: str) -> str:
    return netloc.lower().removeprefix("www.")


def _contains_keyword(haystack: str, keywords: list[str]) -> bool:
    """Word-boundary substring check. Real-world case (ahlmann.nl): a
    plain `"job" in haystack` matched the product page
    "/machine-categorie/greenjob-machines/" (a "GreenJob" equipment line,
    nothing to do with vacancies) because "job" is a bare substring of
    "greenjob". JOB_KEYWORDS are all short, common words ("job", "career",
    "functie", ...) that are exactly the kind of string likely to turn up
    inside an unrelated compound word or slug."""
    return any(
        re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", haystack)
        for kw in keywords
    )


def _find_jobposting_node(node: object) -> dict | None:
    if isinstance(node, dict):
        node_type = node.get("@type")
        if node_type == "JobPosting" or (
            isinstance(node_type, list) and "JobPosting" in node_type
        ):
            return node
        if "@graph" in node:
            found = _find_jobposting_node(node["@graph"])
            if found is not None:
                return found
        for value in node.values():
            if isinstance(value, (dict, list)):
                found = _find_jobposting_node(value)
                if found is not None:
                    return found
    elif isinstance(node, list):
        for item in node:
            found = _find_jobposting_node(item)
            if found is not None:
                return found
    return None


class GenericScraper(BaseScraper):
    def __init__(
        self,
        company_slug: str,
        base_url: str,
        config: ScraperConfig | None = None,
    ) -> None:
        self.company_slug = company_slug
        self.base_url = base_url
        self.name = f"generic_{company_slug.replace('-', '_')}"
        self._title_search_term = self._extract_search_term(base_url)
        super().__init__(config)

    @staticmethod
    def _extract_search_term(base_url: str) -> str | None:
        """Some sites' own "search=<term>" (or "q=<term>") query parameter
        - the URL you get from typing into the site's own search box - is
        the clearest possible signal of which subset of vacancies someone
        actually wants tracked. Worth honoring ourselves because a good
        few career sites apply that filter client-side only: a plain GET
        (even through Playwright - the client-side filtering never fires
        without a real user interaction) silently ignores it and returns
        the company's entire job board instead. Real-world case
        (duravermeer.nl/werken-bij/vacatures?search=monteur): the intended
        ~10 monteur-related postings turned into 360 covering every
        department, because the site never actually applies "search=" to
        its server-rendered (or even its client-rendered) result list.
        """
        query = parse_qs(urlparse(base_url).query)
        values = query.get("search") or query.get("q")
        if not values or not values[0].strip():
            return None
        return normalize_text(values[0])

    # -- listing / pagination --------------------------------------------
    def collect_links(self) -> list[str]:
        links: list[str] = []
        visited: set[str] = set()
        page_url: str | None = self.base_url

        for _ in range(MAX_GENERIC_PAGES):
            if page_url is None or page_url in visited:
                break
            visited.add(page_url)

            response = self.fetch(page_url)
            if response is None:
                break

            soup = BeautifulSoup(response.text, "lxml")
            links.extend(self._extract_job_like_links(soup, page_url))
            page_url = self._find_next_page(soup, page_url)

        if len(set(links)) < MIN_LINKS_BEFORE_JS_FALLBACK:
            # A plain GET found (almost) nothing - a common sign the vacancy
            # list is populated client-side via JavaScript rather than
            # server-rendered (e.g. a "TalentSoft"-style widget that fills
            # an empty <section> after an XHR call). Retry the first page
            # through a headless browser and merge in anything new; per the
            # project guideline this is only a fallback, not the default.
            rendered_html = self.fetch_rendered(self.base_url)
            if rendered_html:
                soup = BeautifulSoup(rendered_html, "lxml")
                rendered_links = self._extract_job_like_links(soup, self.base_url)
                links = list(dict.fromkeys(links + rendered_links))

        return links

    def _extract_job_like_links(self, soup: BeautifulSoup, page_url: str) -> list[str]:
        base_parsed = urlparse(self.base_url)
        base_segments = [s for s in base_parsed.path.split("/") if s]
        base_host = _normalize_host(base_parsed.netloc)

        found: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:")):
                continue

            absolute = urljoin(page_url, href)
            parsed = urlparse(absolute)
            # Compare hosts with "www." ignored: many sites redirect between
            # the www and bare form (or mix both across pages), and a site's
            # own vacancy links should never be treated as "external" just
            # because of that.
            if _normalize_host(parsed.netloc) != base_host:
                continue
            if parsed.path.rstrip("/") == base_parsed.path.rstrip("/"):
                continue

            # Keyword checks use the path, link text and CSS classes - never
            # the raw href/domain: a "werkenbij<company>.nl" careers domain
            # (a very common Dutch naming convention) contains "werkenbij"
            # in every single link's netloc, which would otherwise
            # false-positive on every nav link on the site. CSS classes are
            # included because job-listing cards are commonly marked up as
            # e.g. class="block block--vacature" with no keyword in the URL
            # or visible text at all (the vacancy title lives in an inner
            # heading, not the link text itself).
            class_text = " ".join(anchor.get("class") or [])
            anchor_text = anchor.get_text(" ", strip=True)
            haystack = f"{parsed.path} {anchor_text} {class_text}".lower()
            if any(bad in haystack for bad in EXCLUDE_KEYWORDS):
                continue
            if anchor_text.strip().lower() in _GENERIC_LISTING_LINK_TEXTS:
                continue

            link_segments = [s for s in parsed.path.split("/") if s]
            # Only a real signal when the listing page has its own sub-path
            # (e.g. "/vacatures"): with base_segments empty (the listing IS
            # the site root - common for small single-page WordPress sites),
            # "link_segments[:0] == []" is trivially true for every link on
            # the domain, which would treat the whole nav/footer as vacancies.
            is_child_of_listing = (
                len(base_segments) > 0
                and link_segments[: len(base_segments)] == base_segments
                and len(link_segments) > len(base_segments)
            )
            matches_keyword = _contains_keyword(haystack, JOB_KEYWORDS)

            if is_child_of_listing or matches_keyword:
                found.append(absolute)

        return found

    @staticmethod
    def _find_next_page(soup: BeautifulSoup, page_url: str) -> str | None:
        rel_next = soup.find("a", rel=lambda v: v and "next" in v)
        if isinstance(rel_next, Tag) and rel_next.get("href"):
            return urljoin(page_url, rel_next["href"])

        for anchor in soup.find_all("a", href=True):
            text = anchor.get_text(strip=True).lower()
            if text in _NEXT_LINK_TEXTS:
                return urljoin(page_url, anchor["href"])

        return None

    # -- detail page --------------------------------------------------------
    def parse_detail(self, url: str, html: str) -> ScrapedVacancy | None:
        vacancy = self._parse_detail_html(url, html)

        if self._looks_thin(vacancy):
            # A plain GET returned a near-empty description - the vacancy
            # detail is very likely populated client-side (seen in practice
            # on a Hays-powered microsite where the static page only carries
            # the surrounding site chrome). Re-fetch through a headless
            # browser and re-parse; keep the static result if rendering
            # fails or turns out no richer, rather than losing it.
            rendered_html = self.fetch_rendered(url)
            if rendered_html:
                rendered_vacancy = self._parse_detail_html(url, rendered_html)
                if rendered_vacancy is not None:
                    vacancy = rendered_vacancy

        if vacancy is not None and self._title_search_term is not None:
            if self._title_search_term not in normalize_text(vacancy.original_title):
                # The careers URL itself asked to be scoped to this term -
                # honor that even though the site's own "search=" filter
                # doesn't (see _extract_search_term).
                return None

        return vacancy

    def _parse_detail_html(self, url: str, html: str) -> ScrapedVacancy | None:
        soup = BeautifulSoup(html, "lxml")

        job_posting = self._extract_job_posting_jsonld(soup)
        if job_posting is not None:
            vacancy = self._vacancy_from_jsonld(url, job_posting)
            if vacancy is not None:
                if not vacancy.salary_text:
                    # Real-world case (careers.boels.com): the JobPosting
                    # has no baseSalary AND its own "description" field is
                    # itself only a partial excerpt of the page (missing
                    # the "Wat wij bieden" benefits section) - so a missing
                    # baseSalary does not mean the page doesn't publish a
                    # salary. Scan the full rendered page the same way the
                    # no-JSON-LD heuristic path already does before
                    # accepting "no salary published".
                    main = soup.find("main") or soup.find("article") or soup.body
                    fallback_salary = self._extract_salary_sentence(main) if main else None
                    if fallback_salary:
                        vacancy = vacancy.model_copy(update={"salary_text": fallback_salary})
                return vacancy

        field_list_vacancy = self._vacancy_from_field_list(url, soup)
        if field_list_vacancy is not None:
            return field_list_vacancy

        return self._vacancy_from_heuristics(url, soup)

    @staticmethod
    def _looks_thin(vacancy: ScrapedVacancy | None) -> bool:
        if vacancy is None:
            return True
        description_len = len(vacancy.description or "")
        return description_len < MIN_DESCRIPTION_CHARS_BEFORE_JS_FALLBACK

    @staticmethod
    def _extract_job_posting_jsonld(soup: BeautifulSoup) -> dict | None:
        for script in soup.find_all("script", type="application/ld+json"):
            raw = script.string or script.get_text()
            if not raw or not raw.strip():
                continue
            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue
            node = _find_jobposting_node(data)
            if node is not None:
                return node
        return None

    def _vacancy_from_jsonld(self, url: str, jp: dict) -> ScrapedVacancy | None:
        title = str(jp.get("title") or "").strip()
        if not title:
            return None

        description = self._html_field_to_text(jp.get("description"))
        requirements = self._html_field_to_text(
            jp.get("qualifications") or jp.get("experienceRequirements")
        )

        location, province = self._location_from_jsonld(jp)
        salary_text = self._salary_text_from_jsonld(jp)
        published_at = self._parse_date(jp.get("datePosted"))

        education_level = None
        edu = jp.get("educationRequirements")
        if isinstance(edu, str):
            education_level = edu
        elif isinstance(edu, dict):
            education_level = edu.get("credentialCategory")

        external_id = None
        identifier = jp.get("identifier")
        if isinstance(identifier, dict):
            external_id = identifier.get("value")
        if not external_id:
            external_id = url.rstrip("/").split("/")[-1]

        return ScrapedVacancy(
            external_id=str(external_id),
            original_title=title,
            location=location,
            province=province,
            education_level=education_level,
            description=description,
            requirements=requirements,
            salary_text=salary_text,
            vacancy_url=url,
            published_at=published_at,
            raw_data={"source": "jsonld"},
        )

    @staticmethod
    def _html_field_to_text(value: object) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        return BeautifulSoup(value, "lxml").get_text("\n", strip=True) or None

    @staticmethod
    def _location_from_jsonld(jp: dict) -> tuple[str | None, str | None]:
        job_location = jp.get("jobLocation")
        if isinstance(job_location, list):
            job_location = job_location[0] if job_location else None
        if not isinstance(job_location, dict):
            return None, None
        address = job_location.get("address")
        if not isinstance(address, dict):
            return None, None
        location = address.get("addressLocality") or address.get("addressRegion")
        return location, province_for_city(location)

    @staticmethod
    def _salary_text_from_jsonld(jp: dict) -> str | None:
        base_salary = jp.get("baseSalary")
        if not isinstance(base_salary, dict):
            return None
        if base_salary.get("currency") not in (None, "EUR"):
            return None

        value = base_salary.get("value")
        if not isinstance(value, dict):
            return None
        if value.get("currency") not in (None, "EUR"):
            return None

        unit = str(value.get("unitText") or "").upper()
        period_word = {"HOUR": "per uur", "MONTH": "per maand", "YEAR": "per jaar"}.get(unit)
        if not period_word:
            return None

        min_v, max_v, single_v = value.get("minValue"), value.get("maxValue"), value.get("value")
        if min_v is not None and max_v is not None:
            return f"€{min_v} - €{max_v} {period_word}"
        if single_v is not None:
            return f"€{single_v} {period_word}"
        return None

    @staticmethod
    def _parse_date(raw: object) -> datetime | None:
        if not isinstance(raw, str) or not raw.strip():
            return None
        try:
            return dateutil_parser.isoparse(raw)
        except (ValueError, TypeError):
            return None

    # -- fixed field-list widgets (no JobPosting JSON-LD, but a known,
    # well-defined markup pattern rather than free-form prose) -------------
    def _vacancy_from_field_list(self, url: str, soup: BeautifulSoup) -> ScrapedVacancy | None:
        """Some ATS widgets render a job as a small set of fixed CSS-class
        fields rather than JobPosting JSON-LD or a plain <h1> - seen on
        Hays-powered "webmicrosites.hays.nl" portals (class names
        "detailedTitle"/"detailedLocation"/"detailedSalary"/etc., shared
        across every company Hays hosts a microsite for). Reading the field
        list directly avoids picking up the site's own masthead <h1>
        ("Hitachi Construction Machinery") instead of the actual job title,
        which a generic <h1>-then-<title> heuristic would do here since the
        masthead heading comes first in the DOM.
        """
        title_el = soup.find(class_="detailedTitle")
        if title_el is None:
            return None
        title = title_el.get_text(strip=True)
        if not title:
            return None

        location_text = self._field_list_value(soup.find(class_="detailedLocation"))
        location = location_text.split(",")[0].strip() if location_text else None
        salary_text = self._field_list_value(soup.find(class_="detailedSalary"))
        external_id = self._field_list_value(soup.find(class_="detailedRef"))

        description_el = soup.find(class_="detailedDescription")
        description = description_el.get_text("\n", strip=True) if description_el else None

        if not salary_text and description_el is not None:
            # The dedicated field is frequently left blank even when the
            # posting does state a salary - seen in practice on Hitachi's
            # microsite, where a range like "Een bruto jaarsalaris tussen
            # €45.000 en €61.500" sits in the free-text description instead
            # of the "Salary/Rate:" field. Same €-sentence scan the plain
            # heuristic path already uses.
            salary_text = self._extract_salary_sentence(description_el)

        return ScrapedVacancy(
            external_id=external_id or url.rstrip("/").split("/")[-1],
            original_title=title,
            location=location,
            province=province_for_city(location),
            description=description,
            salary_text=salary_text,
            vacancy_url=url,
            raw_data={"source": "field_list"},
        )

    @staticmethod
    def _field_list_value(el: Tag | None) -> str | None:
        """Strips a field's leading "<span>Label:</span>" prefix and returns
        the trailing value, or None when the field has no value (Hays
        microsites render an empty "Salary/Rate:" row on postings that
        simply don't publish one - never fabricate a value for those)."""
        if el is None:
            return None
        label = el.find("span")
        if label is not None:
            label.extract()
        text = el.get_text(" ", strip=True)
        return text or None

    # -- heuristic fallback (no structured data found) ----------------------
    def _vacancy_from_heuristics(self, url: str, soup: BeautifulSoup) -> ScrapedVacancy | None:
        title_tag = soup.find("h1") or soup.find("title")
        if title_tag is None:
            self.log_error(f"no title found on {url}, skipping")
            return None
        title = title_tag.get_text(strip=True)
        if not title:
            self.log_error(f"empty title on {url}, skipping")
            return None
        normalized_title = normalize_text(title)
        if normalized_title in _GENERIC_LISTING_TITLES or normalized_title.startswith(
            _LANDING_PAGE_TITLE_PREFIXES
        ):
            # An overview/index or "Kom werken bij <Company>" landing page
            # (often a second-language version, e.g. "/en/job-vacancies/",
            # or matched via the "werken-bij" job keyword in its own URL)
            # that happened to match the job-like link heuristics in
            # collect_links - not an actual posting.
            self.log_error(f"looks like a listing/landing page, not a vacancy: {url}")
            return None
        if title.startswith(("#", "@")):
            # A hashtag/campaign page (e.g. "#onswerk", a company-culture
            # page slipping through as a "child of the listing path" URL)
            # - never a real job title.
            self.log_error(f"title looks like a campaign tag, not a vacancy: {url}")
            return None

        main = soup.find("main") or soup.find("article") or soup.body
        description = main.get_text("\n", strip=True) if main else None
        salary_text = self._extract_salary_sentence(main) if main else None
        location = self._guess_location_from_icon(soup) or (
            self._guess_location(main.get_text(" ", strip=True)) if main else None
        )

        return ScrapedVacancy(
            external_id=url.rstrip("/").split("/")[-1],
            original_title=title,
            location=location,
            province=province_for_city(location),
            description=description,
            salary_text=salary_text,
            vacancy_url=url,
            raw_data={"source": "heuristic"},
        )

    @staticmethod
    def _extract_salary_sentence(container: Tag) -> str | None:
        candidates = [
            tag.get_text(" ", strip=True)
            for tag in container.find_all(["li", "p"])
            if "€" in tag.get_text()
        ]
        return " ".join(candidates) if candidates else None

    @staticmethod
    def _guess_location(text: str) -> str | None:
        normalized = normalize_text(text)
        for city in CITY_TO_PROVINCE:
            pattern = r"(?<![a-z0-9])" + re.escape(city) + r"(?![a-z0-9])"
            if re.search(pattern, normalized):
                return city.title()
        return None

    @staticmethod
    def _guess_location_from_icon(soup: BeautifulSoup) -> str | None:
        """A map-marker/location-pin icon (Font Awesome's "map-marker-alt"
        or similar - a near-universal convention, not specific to any one
        site or page builder) next to a short bit of text is a much more
        precise location signal than scanning prose for a known city name,
        and works even for towns too small to be in CITY_TO_PROVINCE."""
        icon = soup.find(
            lambda tag: tag.name in ("svg", "i", "span", "use")
            and tag.get("class")
            and any(
                "map-marker" in cls.lower() or "location-pin" in cls.lower()
                for cls in tag.get("class")
            )
        )
        if icon is None:
            return None

        container: Tag | None = icon
        for _ in range(5):
            container = container.parent if container else None
            if container is None or not isinstance(container, Tag):
                return None
            text = container.get_text(" ", strip=True)
            if text and len(text) <= 60:
                return text
        return None
