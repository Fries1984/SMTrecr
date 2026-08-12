"""One-shot import of a single vacancy from an arbitrary URL - e.g. one a
human found by browsing Google Jobs themselves (scraping Google's own
search results is against its Terms of Service and gets blocked in
practice, so that page is never fetched by this codebase; only individual
vacancy pages a person chooses to paste in are).

No company/listing context is assumed ahead of time, unlike a normal site
scrape. The vacancy is only saved when the page itself states BOTH a
company name and a published salary - never guessed - otherwise this
reports why it was skipped.

    PYTHONPATH=src python -m scraper.import_vacancy <url>

Prints exactly one JSON object to stdout (logging goes to stderr as usual):
    {"success": true, ...vacancy fields...}
    {"success": false, "reason": "..."}
"""
from __future__ import annotations

import json
import re
import sys
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from .config import CONFIG
from .db import SupabaseRepo
from .normalization import TitleNormalizer, load_aliases_from_rows, normalize_text
from .pipeline import build_vacancy_record
from .salary import parse_salary
from .sites.generic import GenericScraper


def _extract_company_name(soup: BeautifulSoup) -> str | None:
    job_posting = GenericScraper._extract_job_posting_jsonld(soup)
    if job_posting is not None:
        org = job_posting.get("hiringOrganization")
        if isinstance(org, dict):
            name = org.get("name")
            if isinstance(name, str) and name.strip():
                return name.strip()

    og_site = soup.find("meta", attrs={"property": "og:site_name"})
    if og_site and og_site.get("content", "").strip():
        return og_site["content"].strip()

    return None


def _slugify(name: str) -> str:
    slug = normalize_text(name).replace(" ", "-")
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "onbekend-bedrijf"


def _result(**kwargs: object) -> int:
    print(json.dumps(kwargs))
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return _result(success=False, reason="Geen URL opgegeven.")
    url = argv[0]

    session = requests.Session()
    session.headers.update({"User-Agent": CONFIG.user_agent})
    try:
        response = session.get(url, timeout=CONFIG.timeout_seconds)
        response.raise_for_status()
    except requests.RequestException as exc:
        return _result(success=False, reason=f"Kon de pagina niet ophalen: {exc}")

    soup = BeautifulSoup(response.text, "lxml")
    scraper = GenericScraper(company_slug="import", base_url=url)
    scraped = scraper.parse_detail(url, response.text)
    if scraped is None:
        return _result(
            success=False,
            reason="Geen duidelijke vacaturetitel gevonden op deze pagina.",
        )

    company_name = _extract_company_name(soup)
    if not company_name:
        return _result(
            success=False,
            reason="Geen bedrijfsnaam gevonden op de pagina - dit wordt niet automatisch geraden.",
        )

    parsed_salary = parse_salary(scraped.salary_text)
    if not parsed_salary.salary_published:
        return _result(
            success=False,
            reason=f"Geen gepubliceerd salaris gevonden op deze pagina (bedrijf: {company_name}).",
        )

    repo = SupabaseRepo(CONFIG)

    slug = _slugify(company_name)
    company = repo.get_company_by_slug(slug)
    if company is None:
        # Best-effort matching: a differently-worded company name (e.g. "Acme
        # B.V." vs. an existing "Acme") produces a new company row rather
        # than merging - acceptable for a one-off import, worth a glance on
        # /concurrenten afterwards.
        domain = urlparse(url).netloc
        insert_res = (
            repo.client.table("companies")
            .insert(
                {
                    "name": company_name,
                    "slug": slug,
                    "website_url": f"https://{domain}" if domain else None,
                    "is_smt": False,
                    "is_active": True,
                    "notes": "Automatisch aangemaakt via losse vacature-import (URL-plak).",
                }
            )
            .execute()
        )
        company = insert_res.data[0]

    job_family_ids = repo.get_job_family_ids()
    aliases = load_aliases_from_rows(repo.get_title_alias_rows())
    normalizer = TitleNormalizer(aliases=aliases, job_family_ids=job_family_ids)
    manual_rules = repo.get_active_manual_rules()

    record = build_vacancy_record(company["id"], scraped, normalizer, manual_rules)
    action = repo.upsert_vacancy(record)

    run_row = repo.start_scrape_run(company["id"], "manual_url_import")
    repo.finish_scrape_run(
        run_row["id"],
        status="success",
        vacancies_found=1,
        vacancies_created=1 if action == "created" else 0,
        vacancies_updated=1 if action == "updated" else 0,
        vacancies_closed=0,
        errors=[],
    )

    return _result(
        success=True,
        action=action,
        title=record.original_title,
        company_name=company["name"],
        salary_min=record.salary_min,
        salary_max=record.salary_max,
        salary_period=record.salary_period,
        classification_status=record.classification_status,
        vacancy_url=record.vacancy_url,
    )


if __name__ == "__main__":
    sys.exit(main())
