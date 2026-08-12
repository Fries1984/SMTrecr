"""Supabase access layer for the scraper process.

Always uses the service-role key (server-side only, bypasses RLS by
design) - this module must never be imported from anything that ships to a
browser.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from supabase import Client, create_client

from .config import ScraperConfig
from .models import VacancyRecord

logger = logging.getLogger(__name__)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseRepo:
    def __init__(self, config: ScraperConfig) -> None:
        if not config.supabase_url or not config.supabase_service_role_key:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set to run a scraper."
            )
        self.client: Client = create_client(
            config.supabase_url, config.supabase_service_role_key
        )

    # -- reference data ---------------------------------------------------
    def get_company_by_slug(self, slug: str) -> dict | None:
        res = self.client.table("companies").select("*").eq("slug", slug).execute()
        return res.data[0] if res.data else None

    def get_active_companies(self) -> list[dict]:
        res = self.client.table("companies").select("*").eq("is_active", True).execute()
        return res.data

    def get_job_family_ids(self) -> dict[str, str]:
        res = self.client.table("job_families").select("id, name").execute()
        return {row["name"]: row["id"] for row in res.data}

    def get_title_alias_rows(self) -> list[dict]:
        res = self.client.table("title_aliases").select("alias, job_families(name)").execute()
        return res.data

    def get_active_manual_rules(self) -> list[dict]:
        res = (
            self.client.table("manual_classification_rules")
            .select("*, job_families(name)")
            .eq("is_active", True)
            .execute()
        )
        rows = []
        for row in res.data:
            row = dict(row)
            row["job_family_name"] = (row.pop("job_families", None) or {}).get("name")
            rows.append(row)
        return rows

    # -- scrape_runs --------------------------------------------------------
    def start_scrape_run(self, company_id: str, scraper_name: str) -> dict:
        res = (
            self.client.table("scrape_runs")
            .insert(
                {
                    "company_id": company_id,
                    "scraper_name": scraper_name,
                    "status": "running",
                    "started_at": now_iso(),
                }
            )
            .execute()
        )
        return res.data[0]

    def finish_scrape_run(
        self,
        run_id: str,
        *,
        status: str,
        vacancies_found: int,
        vacancies_created: int,
        vacancies_updated: int,
        vacancies_closed: int,
        errors: list[str],
    ) -> None:
        self.client.table("scrape_runs").update(
            {
                "status": status,
                "finished_at": now_iso(),
                "vacancies_found": vacancies_found,
                "vacancies_created": vacancies_created,
                "vacancies_updated": vacancies_updated,
                "vacancies_closed": vacancies_closed,
                "errors_count": len(errors),
                "error_log": errors,
            }
        ).eq("id", run_id).execute()

    def get_previous_successful_run_started_at(
        self, company_id: str, exclude_run_id: str
    ) -> str | None:
        res = (
            self.client.table("scrape_runs")
            .select("started_at")
            .eq("company_id", company_id)
            .eq("status", "success")
            .neq("id", exclude_run_id)
            .order("started_at", desc=True)
            .limit(1)
            .execute()
        )
        return res.data[0]["started_at"] if res.data else None

    # -- vacancies ------------------------------------------------------
    def get_active_vacancies(self, company_id: str) -> list[dict]:
        res = (
            self.client.table("vacancies")
            .select("id, vacancy_url, content_hash, last_seen_at")
            .eq("company_id", company_id)
            .eq("is_active", True)
            .execute()
        )
        return res.data

    def find_vacancy(self, company_id: str, vacancy_url: str) -> dict | None:
        res = (
            self.client.table("vacancies")
            .select(
                "id, content_hash, first_seen_at, is_active, classification_status, "
                "job_family_id, excluded_reason, ai_reason"
            )
            .eq("company_id", company_id)
            .eq("vacancy_url", vacancy_url)
            .execute()
        )
        return res.data[0] if res.data else None

    def upsert_vacancy(self, record: VacancyRecord) -> str:
        """Creates or updates a vacancy keyed on (company_id, vacancy_url).
        Returns 'created', 'updated', or 'unchanged'."""
        existing = self.find_vacancy(record.company_id, record.vacancy_url)
        payload = record.model_dump()
        payload["last_seen_at"] = now_iso()
        payload["is_active"] = True
        payload["closed_at"] = None

        if existing is None:
            payload["first_seen_at"] = payload["last_seen_at"]
            self.client.table("vacancies").insert(payload).execute()
            return "created"

        if existing["content_hash"] == record.content_hash and existing["is_active"]:
            # Content unchanged, still live: just bump last_seen_at.
            self.client.table("vacancies").update(
                {"last_seen_at": payload["last_seen_at"]}
            ).eq("id", existing["id"]).execute()
            return "unchanged"

        payload["first_seen_at"] = existing["first_seen_at"]

        if existing["classification_status"] in ("manual", "excluded") and record.classification_status not in (
            "manual",
            "excluded",
        ):
            # A reviewer corrected or excluded this vacancy directly from
            # /controle without saving it as a reusable rule (or a rule
            # exists but no longer matches, e.g. the title changed
            # slightly). The scraped content changed since then, so this
            # is a real update, but the freshly recomputed classification
            # must not silently overwrite a human decision - only a new
            # human action (or a matching manual rule, which already wins
            # via `record.classification_status` above) should be able to
            # change it again.
            payload["classification_status"] = existing["classification_status"]
            payload["job_family_id"] = existing["job_family_id"]
            payload["excluded_reason"] = existing["excluded_reason"]
            payload["ai_reason"] = existing["ai_reason"]

        self.client.table("vacancies").update(payload).eq("id", existing["id"]).execute()
        return "updated"

    def close_vacancy(self, vacancy_id: str) -> None:
        self.client.table("vacancies").update(
            {"is_active": False, "closed_at": now_iso()}
        ).eq("id", vacancy_id).execute()

    def get_active_vacancies_for_snapshot(self, company_id: str) -> list[dict]:
        res = (
            self.client.table("vacancies")
            .select("job_family_id, salary_min_fte, salary_max_fte")
            .eq("company_id", company_id)
            .eq("is_active", True)
            .neq("classification_status", "excluded")
            .execute()
        )
        return res.data

    # -- trend snapshots ---------------------------------------------------
    def upsert_company_snapshot(
        self, company_id: str, snapshot_date: str, active_vacancy_count: int
    ) -> None:
        self.client.table("company_snapshots").upsert(
            {
                "company_id": company_id,
                "snapshot_date": snapshot_date,
                "active_vacancy_count": active_vacancy_count,
            },
            on_conflict="company_id,snapshot_date",
        ).execute()

    def upsert_job_family_salary_snapshots(
        self, company_id: str, snapshot_date: str, rows: list[dict]
    ) -> None:
        """rows: [{"job_family_id", "vacancy_count", "avg_salary_min_fte",
        "avg_salary_max_fte"}, ...] - one per job family with at least one
        active, salary-published vacancy that day."""
        if not rows:
            return
        payload = [
            {
                "company_id": company_id,
                "snapshot_date": snapshot_date,
                **row,
            }
            for row in rows
        ]
        self.client.table("job_family_salary_snapshots").upsert(
            payload, on_conflict="company_id,job_family_id,snapshot_date"
        ).execute()
