"""Excludes vacancies that have nothing to do with SMT's own business
(dealer sales, service, parts, rental of heavy equipment) - explicit
request: SMT only wants to see monteur-type postings (sorted into one of
4 functiegroepen - see normalization.py) plus its other real recruiting
categories (parts, sales, rental, service coordination), never chauffeurs,
machine operators, recycling/logistics operations staff, or corporate
support roles, and never anything left sitting in a review queue.

Keyword-based and title-only (never the description, which is prone to
mentioning unrelated departments in passing) so it stays precise and
auditable. Matching is plain substring, not word-boundary: Dutch compounds
words freely ("portaalchauffeur", "heftruckchauffeur", "vrachtwagenmonteur"
all contain "chauffeur"/"monteur" with no space), and every keyword here is
deliberately a distinctive multi-word phrase or an otherwise-unambiguous
word, so the false-positive risk a word-boundary check guards against in
normalization.py's short positive aliases doesn't apply the same way here.

Every exclusion records which keyword triggered it
(VacancyRecord.excluded_reason) so the decision stays reviewable - this
never silently drops a vacancy, it's shown behind an explicit filter on
the dashboard instead, and a manual family assignment via /controle always
overrides it (see pipeline.py).
"""
from __future__ import annotations

from .normalization import normalize_text

EXCLUSION_KEYWORDS: list[str] = [
    # IT / software / data
    "it support",
    "workplace support",
    "software engineer",
    "software developer",
    "data engineer",
    "data analyst",
    "data scientist",
    "devops",
    "system administrator",
    "netwerkbeheerder",
    "it manager",
    "dynamics 365",
    # marketing / communicatie
    "marketing",
    "communicatie",
    "communications",
    "content creator",
    "social media",
    # HR
    "human resources",
    "hr manager",
    "hr adviseur",
    "hr business partner",
    "hr stagiair",
    "recruiter",
    "recruitment",
    "personeelszaken",
    "talent acquisition",
    # finance / legal
    "controller",
    "accountant",
    "boekhoud",
    "juridisch",
    "legal counsel",
    "fiscalist",
    "financial analyst",
    "pricing analyst",
    "insurance officer",
    "internal auditor",
    "category buyer",
    # corporate/office support with no dealer-operations analog
    "sales operations",
    "business analyst",
    "compliance officer",
    "corporate strategy",
    "backoffice",
    "casemanager",
    "executive assistant",
    "customer insights",
    "operational excellence",
    "office manager",
    "vestigingsmanager",
    "management assistent",
    "administratief medewerker",
    "service support",
    "flow coordinator",
    # health / safety / environment / quality - a real discipline, just not
    # one SMT (or any dealer) recruits for as its own functiegroep
    "sheq",
    "health specialist",
    "environmental specialist",
    "health & safety",
    "health and safety",
    "hse manager",
    # drivers - operate a vehicle, don't maintain equipment (real-world
    # cases: careers.renewi.com, vanwerven.nl - "chauffeur" compounds
    # freely in Dutch: portaalchauffeur, heftruckchauffeur,
    # dumperchauffeur, vrachtwagenchauffeur, tractorchauffeur, ...)
    "chauffeur",
    # machine/plant operators - operate equipment, don't repair it
    # (real-world cases: careers.renewi.com, vanwerven.nl)
    "machinist",
    "operator",
    # construction/earthworks trades - different trade than a mechanic
    # (real-world case: vanwerven.nl)
    "grondwerker",
    "handsloper",
    # recycling/waste-logistics plant operations - not equipment
    # maintenance (real-world case: careers.renewi.com)
    "medewerker recycling",
    "trainee processing",
    "supply chain",
    "customer service",
    "customer office",
    "weegbrug",
    "chef d'equipe",
    "hoofd transport",
    "planner",
    "teamleider transport",
    "voorman logistiek",
    "meewerkend teamleider",
    "supervisor productie",
    "ingangscontroleur",
    "operationeel manager",
]

# Plain substring, deliberately not word-boundary (see module docstring).
_NORMALIZED_KEYWORDS: list[tuple[str, str]] = [
    (normalize_text(keyword), keyword) for keyword in EXCLUSION_KEYWORDS
]


def excluded_reason(original_title: str) -> str | None:
    """Returns the matched keyword when the title signals a function
    unrelated to SMT's business, else None. First match wins - keyword
    order doesn't otherwise matter since none of them are prefixes of one
    another in a way that would change the outcome."""
    normalized = normalize_text(original_title)
    for normalized_keyword, keyword in _NORMALIZED_KEYWORDS:
        if normalized_keyword in normalized:
            return keyword
    return None
