"""Tests for SupabaseRepo.upsert_vacancy - in particular that a human
correction (classification_status 'manual'/'excluded', set directly from
/controle without necessarily going through a reusable rule) survives a
re-scrape whose content changed, instead of being silently overwritten by
the freshly recomputed classification. See db.py:upsert_vacancy.
"""
from __future__ import annotations

from scraper.db import SupabaseRepo
from scraper.models import VacancyRecord


class FakeQuery:
    def __init__(self, table: "FakeTable", op: str, payload: dict | None = None) -> None:
        self.table = table
        self.op = op
        self.payload = payload
        self.filters: dict[str, object] = {}

    def eq(self, column: str, value: object) -> "FakeQuery":
        self.filters[column] = value
        return self

    def select(self, *_args, **_kwargs) -> "FakeQuery":
        return self

    def execute(self) -> "FakeResult":
        rows = list(self.table.rows.values())
        for column, value in self.filters.items():
            rows = [r for r in rows if r.get(column) == value]

        if self.op == "select":
            return FakeResult(rows)

        if self.op == "insert":
            row = dict(self.payload)
            row.setdefault("id", str(len(self.table.rows) + 1))
            self.table.rows[row["id"]] = row
            return FakeResult([row])

        if self.op == "update":
            for row in rows:
                row.update(self.payload)
            return FakeResult(rows)

        raise AssertionError(f"unsupported op {self.op}")


class FakeTable:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    def select(self, *_args, **_kwargs) -> FakeQuery:
        return FakeQuery(self, "select")

    def insert(self, payload: dict) -> FakeQuery:
        return FakeQuery(self, "insert", payload)

    def update(self, payload: dict) -> FakeQuery:
        return FakeQuery(self, "update", payload)


class FakeResult:
    def __init__(self, data: list[dict]) -> None:
        self.data = data


class FakeClient:
    def __init__(self) -> None:
        self.tables: dict[str, FakeTable] = {}

    def table(self, name: str) -> FakeTable:
        return self.tables.setdefault(name, FakeTable())


def make_repo() -> tuple[SupabaseRepo, FakeClient]:
    repo = SupabaseRepo.__new__(SupabaseRepo)
    client = FakeClient()
    repo.client = client
    return repo, client


def make_record(**overrides) -> VacancyRecord:
    defaults = dict(
        company_id="company-1",
        original_title="Allround Monteur",
        vacancy_url="https://example.com/vacature/1",
        content_hash="hash-a",
        classification_status="needs_review",
        job_family_id=None,
        excluded_reason=None,
        ai_reason=None,
    )
    defaults.update(overrides)
    return VacancyRecord(**defaults)


def test_manual_correction_survives_content_change_without_matching_rule():
    """A reviewer excluded this vacancy from /controle (no reusable rule
    saved, or the rule no longer matches). The site then edits the posting
    text, so content_hash changes on the next scrape and the classifier
    finds nothing forcing exclusion anymore - the human decision must still
    win."""
    repo, client = make_repo()
    client.tables["vacancies"] = FakeTable()
    client.tables["vacancies"].rows["1"] = {
        "id": "1",
        "company_id": "company-1",
        "vacancy_url": "https://example.com/vacature/1",
        "content_hash": "hash-a",
        "first_seen_at": "2026-01-01T00:00:00+00:00",
        "is_active": True,
        "classification_status": "excluded",
        "job_family_id": None,
        "excluded_reason": "manual: handmatig uitgesloten via /controle",
        "ai_reason": None,
    }

    record = make_record(
        content_hash="hash-b",  # scraped text changed
        classification_status="needs_review",  # freshly recomputed, no rule matched
        job_family_id="family-x",
    )

    action = repo.upsert_vacancy(record)

    assert action == "updated"
    row = client.tables["vacancies"].rows["1"]
    assert row["classification_status"] == "excluded"
    assert row["job_family_id"] is None
    assert row["excluded_reason"] == "manual: handmatig uitgesloten via /controle"
    # Non-classification fields still refresh normally.
    assert row["content_hash"] == "hash-b"


def test_manual_rule_match_overrides_stale_manual_status():
    """If the fresh scrape itself resolves to 'manual'/'excluded' (a
    reusable rule matched), that fresh, authoritative value is written as
    normal - the preservation branch only kicks in when the fresh result
    is *not* manual/excluded."""
    repo, client = make_repo()
    client.tables["vacancies"] = FakeTable()
    client.tables["vacancies"].rows["1"] = {
        "id": "1",
        "company_id": "company-1",
        "vacancy_url": "https://example.com/vacature/1",
        "content_hash": "hash-a",
        "first_seen_at": "2026-01-01T00:00:00+00:00",
        "is_active": True,
        "classification_status": "manual",
        "job_family_id": "family-old",
        "excluded_reason": None,
        "ai_reason": None,
    }

    record = make_record(
        content_hash="hash-b",
        classification_status="excluded",
        job_family_id=None,
        excluded_reason="manual: handmatig uitgesloten via /controle",
    )

    repo.upsert_vacancy(record)

    row = client.tables["vacancies"].rows["1"]
    assert row["classification_status"] == "excluded"
    assert row["job_family_id"] is None


def test_auto_classification_still_updates_when_previously_auto():
    """Sanity check: the preservation branch must not kick in for ordinary
    (non-manual, non-excluded) existing rows - a normal re-classification
    keeps working."""
    repo, client = make_repo()
    client.tables["vacancies"] = FakeTable()
    client.tables["vacancies"].rows["1"] = {
        "id": "1",
        "company_id": "company-1",
        "vacancy_url": "https://example.com/vacature/1",
        "content_hash": "hash-a",
        "first_seen_at": "2026-01-01T00:00:00+00:00",
        "is_active": True,
        "classification_status": "needs_review",
        "job_family_id": None,
        "excluded_reason": None,
        "ai_reason": None,
    }

    record = make_record(
        content_hash="hash-b",
        classification_status="auto",
        job_family_id="family-x",
    )

    repo.upsert_vacancy(record)

    row = client.tables["vacancies"].rows["1"]
    assert row["classification_status"] == "auto"
    assert row["job_family_id"] == "family-x"


def test_unchanged_content_still_takes_fast_path():
    """Identical content on a still-active row must keep only bumping
    last_seen_at (existing behaviour) - the new preservation logic must not
    change this fast path."""
    repo, client = make_repo()
    client.tables["vacancies"] = FakeTable()
    client.tables["vacancies"].rows["1"] = {
        "id": "1",
        "company_id": "company-1",
        "vacancy_url": "https://example.com/vacature/1",
        "content_hash": "hash-a",
        "first_seen_at": "2026-01-01T00:00:00+00:00",
        "is_active": True,
        "classification_status": "excluded",
        "job_family_id": None,
        "excluded_reason": "manual: handmatig uitgesloten via /controle",
        "ai_reason": None,
    }

    record = make_record(content_hash="hash-a", classification_status="needs_review")

    action = repo.upsert_vacancy(record)

    assert action == "unchanged"
    row = client.tables["vacancies"].rows["1"]
    assert row["classification_status"] == "excluded"
