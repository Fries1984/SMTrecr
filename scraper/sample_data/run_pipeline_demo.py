"""Runs the classification pipeline against sample_vacancies.json, offline -
no network or database required. Useful to see normalization, seniority
classification and salary parsing in action.

    python sample_data/run_pipeline_demo.py
"""
from __future__ import annotations

import json
from pathlib import Path

from scraper.models import ScrapedVacancy
from scraper.normalization import TitleNormalizer
from scraper.pipeline import build_vacancy_record

SAMPLE_FILE = Path(__file__).parent / "sample_vacancies.json"


def main() -> None:
    print(
        "Let op: zonder databaseverbinding zijn er geen job_family UUID's, dus "
        "classificatie_status toont hier altijd 'needs_review' - met een echte "
        "database (zie run.py) wordt dit 'auto' zodra alles herkend is.\n"
    )

    raw = json.loads(SAMPLE_FILE.read_text())
    normalizer = TitleNormalizer()

    for entry in raw:
        scraped = ScrapedVacancy(**entry)
        record = build_vacancy_record(
            company_id="demo-company", scraped=scraped, normalizer=normalizer, manual_rules=[]
        )
        print(f"\n{record.original_title}")
        print(f"  functiegroep:      {record.normalized_title or '(niet herkend)'}")
        print(
            f"  senioriteit:       {record.seniority_level} "
            f"(confidence {record.seniority_confidence}) - {record.seniority_reason}"
        )
        print(
            f"  salaris:           "
            f"{'niet gepubliceerd' if not record.salary_published else f'{record.salary_min}-{record.salary_max} per {record.salary_period}'}"
        )
        print(f"  classificatie:     {record.classification_status}")
        if record.benefits_detail:
            benefits_summary = ", ".join(
                f"{key}={'ja' if entry['offered'] else 'nee'}"
                for key, entry in sorted(record.benefits_detail.items())
            )
            print(f"  arbeidsvoorwaarden: {benefits_summary}")
        else:
            print("  arbeidsvoorwaarden: (niets herkend)")


if __name__ == "__main__":
    main()
