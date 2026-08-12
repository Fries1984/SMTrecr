# SMT Recruitment Intelligence - Scraper

Python 3.12+ scrapers and classification pipeline (normalization, seniority, salary
parsing, deduplication) for the Recruitment Intelligence Platform.

See the [project root README](../README.md) for full setup instructions (database,
scraper and dashboard together).

Quick start:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

cp .env.example .env   # fill in SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY

python -m scraper.run zeppelin_cat   # run the Zeppelin scraper
pytest                                # run the test suite (52 tests)
python sample_data/run_pipeline_demo.py  # offline demo, no database needed
```

## Layout

```
src/scraper/
├── base_scraper.py     BaseScraper: rate limiting, error isolation, orchestration
├── models.py            Pydantic models (ScrapedVacancy, VacancyRecord, ...)
├── normalization.py      Rule-based title -> job family matching
├── seniority.py          starter/medior/senior/onbekend classification
├── salary.py             Dutch salary text -> structured amounts + monthly FTE
├── dedup.py               content_hash, duplicate detection, close-after-2-runs rule
├── manual_rules.py       Applies saved /controle corrections to new scrapes
├── pipeline.py            Combines the above into one VacancyRecord
├── db.py                  Supabase repository (service-role key, server-side only)
├── run.py                 CLI entrypoint
└── sites/
    └── zeppelin.py        Scraper for zeppelin-cat.nl
```

Adding a new site: subclass `BaseScraper`, implement `collect_links()` and
`parse_detail()`, register it in `SCRAPERS` in `run.py`, and add the company to
`companies` (via `/instellingen/bedrijven` or a migration).
