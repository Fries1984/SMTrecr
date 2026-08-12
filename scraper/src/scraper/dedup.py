"""Deduplication helpers.

Primary unique key: (company_id, vacancy_url) - enforced by a unique
constraint in the database, so a normal upsert handles the common case.

content_hash additionally fingerprints title + description + salary so we
can tell whether a still-existing vacancy actually changed (skip a
pointless update) and to flag likely duplicate postings (same company,
same content, different URL) for manual review on /controle.

Closing logic: a vacancy is only marked inactive once it has been missing
from two consecutive *successful* scraper runs, never after a single run
(which could just be a transient scrape failure or site hiccup).
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime


def compute_content_hash(
    title: str,
    description: str | None,
    salary_text: str | None,
) -> str:
    parts = [
        (title or "").strip().lower(),
        (description or "").strip().lower(),
        (salary_text or "").strip().lower(),
    ]
    payload = "||".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def should_close_vacancy(
    last_seen_at: datetime,
    previous_successful_run_started_at: datetime | None,
) -> bool:
    """A vacancy that is missing from the current run is only closed if it
    was *already* missing during the previous successful run too, i.e. its
    last_seen_at predates that run's start. With fewer than one prior
    successful run on record, we never close (not enough evidence yet)."""
    if previous_successful_run_started_at is None:
        return False
    return last_seen_at < previous_successful_run_started_at


def find_potential_duplicate_groups(
    vacancies: list[dict],
) -> list[list[str]]:
    """Groups vacancy ids by (company_id, content_hash) where more than one
    *distinct* vacancy_url shares identical content - a likely duplicate
    posting (e.g. the same job re-listed under a new URL)."""
    groups: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(
        lambda: {"ids": set(), "urls": set()}
    )
    for v in vacancies:
        key = (v["company_id"], v["content_hash"])
        groups[key]["ids"].add(v["id"])
        groups[key]["urls"].add(v["vacancy_url"])

    result = []
    for group in groups.values():
        if len(group["urls"]) > 1:
            result.append(sorted(group["ids"]))
    return result
