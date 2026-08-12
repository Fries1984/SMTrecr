"""Rule-based title normalization.

Maps a raw, as-published job title to one of SMT's standardized job
families. This mirrors the alias data seeded in
supabase/migrations/0003_seed_reference_data.sql so the scraper can run
fully offline/in tests without a database connection; when a Supabase
connection is available, `load_aliases_from_rows` should be used instead so
manually-added aliases (via /controle) are picked up automatically.
"""
from __future__ import annotations

import re
import unicodedata

from .models import TitleNormalization

# job_family name -> known raw title variants (lowercase, as they read in
# Dutch job postings). Order does not matter; matching prefers the longest
# alias so more specific phrases win over generic ones.
DEFAULT_JOB_FAMILY_ALIASES: dict[str, list[str]] = {
    "Monteur in opleiding": [
        "leerling monteur",
        "monteur in opleiding",
        "bbl monteur",
        "bbl-monteur",
        "aankomend monteur",
        "stagiair monteur",
    ],
    "Werkplaatsmonteur": [
        "werkplaatsmonteur",
        "monteur binnendienst",
        "monteur werkplaats",
        "monteur pdi",
        "afleverwerkplaats",
    ],
    "Servicemonteur buitendienst": [
        "servicemonteur buitendienst",
        "buitendienstmonteur",
        "field service engineer",
        "service technician",
        "monteur buitendienst",
        "servicemonteur",
        # Real-world case (Kemp groep: "SERVICE monteurs", plural, space
        # between the words) - the "servicemonteur" alias (no space,
        # singular) doesn't cover this variant.
        "service monteur",
        "service monteurs",
        "onderhoudsmonteur",
        "buitendienst monteur",
    ],
    "Allround monteur": [
        "allround monteur",
        "allround servicemonteur",
        "diagnosemonteur",
        "cat monteur",
        "r&d monteur",
        # Real-world case (Boels, English posting): a bare "Mechanic" title
        # - broadly-deployable, no werkplaats/buitendienst qualifier.
        "mechanic",
        # Real-world case (Van Werven): repairs trucks rather than
        # construction equipment, but the same generalist-mechanic function.
        "vrachtwagenmonteur",
        # Real-world case (Ahlmann): a generalist technician title.
        "allround technicus",
        # Low-specificity fallback: a bare "Monteur <iets>" with no
        # werkplaats/buitendienst/opleiding qualifier is, by definition of
        # lacking one, a general/allround monteur role. Safe because
        # normalization always prefers the longest matching alias.
        "monteur",
    ],
    "Technisch specialist": [
        "technisch specialist",
        "specialist monteur",
        "diagnose specialist",
        "garantiespecialist",
        # "maintenance technician" in its French/Flemish/English forms
        # (real-world case: careers.renewi.com, a Netherlands+Belgium
        # company posting in all three) - same hands-on maintenance role
        # as a technisch specialist, just not phrased in Dutch.
        "maintenance technician",
        "technicien de maintenance",
        "technieker",
    ],
    "Voorman techniek": [
        "voorman techniek",
        "meewerkend voorman",
        "voorman monteur",
        "voorman werkplaats",
        "hoofdmonteur",
        "technisch trainer",
        "chef werkplaats",
        "werkplaatschef",
        "werkplaatsverantwoordelijke",
        "coordinator maintenance",
        "manager maintenance",
    ],
    "Opbouwmonteur": [
        "monteur opbouw",
        "opbouwmonteur",
        "monteur worktools",
        "montagemonteur",
    ],
    "Lasser": [
        "lasser",
    ],
    "Servicecoordinator": [
        "servicecoordinator",
        "service coordinator",
        "planner service",
    ],
    "Partsmedewerker": [
        "partsmedewerker",
        "medewerker onderdelen",
        "magazijnmedewerker parts",
        "magazijnmedewerker",
        "logistiek medewerker",
        # Real-world case (Van der Spek): yard/warehouse worker - closest
        # existing functiegroep to a generic magazijn/werf role.
        "werfmedewerker",
        # Real-world case (JCB): supervisory version of a magazijnmedewerker.
        "chef magazijn",
        # Real-world case (Hitachi): parts-procurement management role.
        "parts procurement",
    ],
    "Verkoper machines": [
        "verkoper machines",
        "sales machines",
        "accountmanager machines",
        "demonstrateur",
        "vertegenwoordiger",
        "accountmanager",
        "sales manager",
    ],
    "Verhuurmedewerker": [
        "verhuurmedewerker",
        "medewerker verhuur",
        "rental coordinator",
        "rental manager",
        # Real-world case (Hitachi): a rental-business role.
        "rental business partner",
    ],
    "Werkvoorbereider": [
        "werkvoorbereider",
        "work preparer",
        # Real-world case (Hitachi): technical project leadership over
        # planning/coordination work - not hands-on repair, but the
        # closest of SMT's functiegroepen to a "voorbereiding" role.
        "technisch projectleider",
        # Real-world case (Renewi): oversees maintenance status of a fleet
        # of heavy equipment - planning/coordination, not hands-on repair.
        "technical fleet officer",
    ],
    "Technisch engineer": [
        "engineer",
        # Real-world case (Boels): a product specialist for surveying/
        # measurement equipment - technical, no better fit among SMT's
        # own functiegroepen.
        "product specialist",
    ],
}


def load_aliases_from_rows(rows: list[dict]) -> dict[str, list[str]]:
    """Builds the alias dict from `title_aliases` joined with `job_families`
    rows, e.g. [{"alias": "leerling monteur", "job_families": {"name": "Monteur in opleiding"}}].
    Falls back to DEFAULT_JOB_FAMILY_ALIASES entries not present in `rows`."""
    aliases: dict[str, list[str]] = {k: list(v) for k, v in DEFAULT_JOB_FAMILY_ALIASES.items()}
    for row in rows:
        family_name = (row.get("job_families") or {}).get("name") or row.get("job_family_name")
        alias = row.get("alias")
        if not family_name or not alias:
            continue
        aliases.setdefault(family_name, [])
        if alias not in aliases[family_name]:
            aliases[family_name].append(alias)
    return aliases


def normalize_text(text: str) -> str:
    """Lowercase, strip accents/diacritics, collapse punctuation to spaces."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _build_alias_index(
    aliases: dict[str, list[str]],
) -> list[tuple[str, str, str]]:
    """Returns (normalized_alias, alias_display, job_family_name), longest first."""
    index: list[tuple[str, str, str]] = []
    for family_name, alias_list in aliases.items():
        for alias in alias_list:
            index.append((normalize_text(alias), alias, family_name))
    index.sort(key=lambda item: len(item[0]), reverse=True)
    return index


class TitleNormalizer:
    """Rule-based normalizer. Stateless aside from its alias index, so a
    single instance can be reused across a scrape run."""

    def __init__(
        self,
        aliases: dict[str, list[str]] | None = None,
        job_family_ids: dict[str, str] | None = None,
    ) -> None:
        self._aliases = aliases if aliases is not None else DEFAULT_JOB_FAMILY_ALIASES
        self._index = _build_alias_index(self._aliases)
        self._job_family_ids = job_family_ids or {}

    def normalize(self, original_title: str) -> TitleNormalization:
        normalized = normalize_text(original_title)

        # 1. exact match: the whole (normalized) title equals a known alias
        for alias_norm, alias_display, family_name in self._index:
            if normalized == alias_norm:
                return TitleNormalization(
                    normalized_title=family_name,
                    job_family_id=self._job_family_ids.get(family_name),
                    job_family_name=family_name,
                    matched_alias=alias_display,
                    method="alias_exact",
                )

        # 2. contains match: an alias phrase appears inside the title,
        # bounded by word edges (longest alias wins - index is pre-sorted)
        for alias_norm, alias_display, family_name in self._index:
            pattern = r"(?<![a-z0-9])" + re.escape(alias_norm) + r"(?![a-z0-9])"
            if re.search(pattern, normalized):
                return TitleNormalization(
                    normalized_title=family_name,
                    job_family_id=self._job_family_ids.get(family_name),
                    job_family_name=family_name,
                    matched_alias=alias_display,
                    method="alias_contains",
                )

        # 3. no rule matched - leave for manual classification, never guess
        return TitleNormalization(method="unmatched")
