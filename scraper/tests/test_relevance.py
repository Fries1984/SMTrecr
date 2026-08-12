import pytest

from scraper.relevance import excluded_reason


@pytest.mark.parametrize(
    "title",
    [
        "IT Workplace Support Engineer",
        "Internship Digital Marketing",
        "Sales Operations Execution Specialist",
        "HR Business Partner",
        "Financial Controller",
    ],
)
def test_excludes_corporate_support_titles(title):
    # Real-world cases (Hitachi via webmicrosites.hays.nl): these have
    # nothing to do with SMT's dealer business (sales/service/parts/rental
    # of heavy equipment).
    assert excluded_reason(title) is not None


@pytest.mark.parametrize(
    "title",
    [
        "Backoffice Medewerker",
        "Casemanager Verzuim",
        "Category Buyer Transportation",
        "Executive Assistant",
        "Internal Auditor",
        "Senior Pricing Analyst",
        "Market & Customer Insights Analist",
        "Operational Excellence Specialist",
    ],
)
def test_excludes_renewi_corporate_support_titles(title):
    # Real-world cases (careers.renewi.com): a waste/recycling logistics
    # company's back-office functions - same "no analog at SMT" reasoning
    # as the Hitachi cases, different company.
    assert excluded_reason(title) is not None


@pytest.mark.parametrize(
    "title",
    [
        "Field Service Engineer",
        "Assistant Manager Parts Procurement",
        "Servicemonteur Buitendienst",
        "Technisch Projectleider",
        "Rental Business Partner",
        "Hydraulic Design Engineer",
        "Chef Magazijn",
        "Mechanic Large Equipment",
        "Vrachtwagenmonteur",
    ],
)
def test_does_not_exclude_dealer_relevant_titles(title):
    # Real-world cases: these ARE the kind of roles SMT itself has, or a
    # plausible competitor analog (rental, parts, service, engineering
    # tied to the equipment itself, or one of the 4 monteur functiegroepen
    # via normalization.py) - must never be auto-excluded.
    assert excluded_reason(title) is None


@pytest.mark.parametrize(
    "title",
    [
        "Chauffeur CE",
        "Internationaal Chauffeur CE",
        "Portaalchauffeur",
        "Heftruckchauffeur",
        "Dumperchauffeur",
        "Kraan & Shovel Machinist",
        "Rupskraanmachinist (lange giek)",
        "Procesoperator",
        "Grondwerker",
        "Handsloper",
        "Medewerker Recycling Schiphol",
        "Customer Service Medewerker",
        "Coördinator Weegbrug",
        "Planner Transport",
        "SHEQ Officer Milieu & Compliance",
        "Office manager",
        "Vestigingsmanager",
    ],
)
def test_excludes_non_monteur_blue_collar_and_operational_titles(title):
    # Explicit request: only monteur-type functions (sorted into one of
    # SMT's 4 functiegroepen) and SMT's other real recruiting categories
    # (parts/sales/rental/service coordination) should ever be visible -
    # drivers, machine/plant operators, and site/logistics operations
    # staff are a different trade and must be hidden, not left in
    # "needs_review" for a human to sort through one by one.
    assert excluded_reason(title) is not None


def test_returns_the_matched_keyword():
    assert excluded_reason("Internship Digital Marketing") == "marketing"


def test_matches_dutch_compound_words_without_a_space():
    # "chauffeur" alone wouldn't match "portaalchauffeur" under a
    # word-boundary check (word-boundary is what normalization.py's
    # positive aliases use) - relevance.py deliberately uses plain
    # substring matching instead so Dutch compounding doesn't require
    # enumerating every prefix combination.
    assert excluded_reason("Portaalchauffeur") == "chauffeur"
