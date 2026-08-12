"""Central, code-configurable taxonomy for the rich arbeidsvoorwaarden
(benefits) model: which categories exist, how each is detected in Dutch
vacancy text, and how heavily each counts toward the future SMT
Competitiveness Score (fase 3 - defined here already so weighting stays in
one place from the start, per the "centraal configureerbaar" requirement).

Detection follows the same deterministic, never-invents philosophy as
normalization.py/relevance.py/salary.py: plain regex over
normalization.normalize_text (accent/case-insensitive), longest/most
specific phrasing wins where it matters, and a match is only trusted after
a nearby-negation check (benefits_classify.py) - "geen auto van de zaak"
must never become company_vehicle=True.

v1 coverage: patterns are pragmatic, not exhaustive - easy to extend per
key without touching the detection engine itself (benefits_classify.py).
"""
from __future__ import annotations

# category -> ordered list of canonical benefit keys. Order defines display
# grouping on /arbeidsvoorwaarden and /controle, not detection behaviour.
BENEFIT_CATEGORIES: dict[str, list[str]] = {
    "mobiliteit": [
        "company_vehicle",
        "service_van",
        "private_vehicle_use",
        "fuel_card",
        "travel_allowance",
        "public_transport_reimbursement",
        "bicycle_plan",
        "lease_bike",
    ],
    "werktijd_en_vergoeding": [
        "paid_travel_time",
        "overtime_compensation",
        "overtime_rate",
        "irregular_hours_allowance",
        "standby_allowance",
        "shift_allowance",
        "time_for_time",
        "flexible_hours",
        "parttime_possible",
    ],
    "financieel": [
        "pension",
        "thirteenth_month",
        "holiday_pay",
        "bonus",
        "performance_bonus",
        "signing_bonus",
        "profit_sharing",
        "collective_labour_agreement",
    ],
    "materiaal": [
        "tools",
        "work_clothing",
        "phone",
        "laptop",
        "tablet",
    ],
    "ontwikkeling": [
        "training_budget",
        "paid_training",
        "internal_academy",
        "certifications",
        "career_growth",
        "coaching",
        "apprenticeship",
    ],
    "verlof": [
        "vacation_days",
        "additional_leave",
        "adv_days",
        "parental_leave_extra",
    ],
    "overig": [
        "healthcare_contribution",
        "employee_discount",
        "gym",
        "lunch",
        "team_events",
    ],
}

ALL_BENEFIT_KEYS: list[str] = [
    key for keys in BENEFIT_CATEGORIES.values() for key in keys
]

# Relative importance for the fase-3 Competitiveness Score's
# "arbeidsvoorwaarden" sub-score. Unlisted keys default to 4 (see
# BENEFIT_WEIGHTS.get(key, DEFAULT_BENEFIT_WEIGHT) at call sites) - not used
# until fase 3, defined now so weighting lives in exactly one place from the
# start.
DEFAULT_BENEFIT_WEIGHT = 4
BENEFIT_WEIGHTS: dict[str, int] = {
    "company_vehicle": 10,
    "private_vehicle_use": 8,
    "paid_travel_time": 10,
    "overtime_compensation": 8,
    "pension": 8,
    "training_budget": 8,
    "bonus": 5,
    "phone": 3,
    "laptop": 2,
    # Defaults for the rest, grouped roughly by how much a candidate in
    # SMT's target roles (monteurs/technici) is likely to weigh them.
    "service_van": 6,
    "fuel_card": 5,
    "travel_allowance": 6,
    "public_transport_reimbursement": 3,
    "bicycle_plan": 2,
    "lease_bike": 2,
    "overtime_rate": 6,
    "irregular_hours_allowance": 5,
    "standby_allowance": 4,
    "shift_allowance": 6,
    "time_for_time": 4,
    "flexible_hours": 3,
    "parttime_possible": 2,
    "thirteenth_month": 6,
    "holiday_pay": 3,
    "performance_bonus": 5,
    "signing_bonus": 4,
    "profit_sharing": 3,
    "collective_labour_agreement": 5,
    "tools": 4,
    "work_clothing": 3,
    "tablet": 1,
    "paid_training": 7,
    "internal_academy": 5,
    "certifications": 5,
    "career_growth": 5,
    "coaching": 3,
    "apprenticeship": 3,
    "vacation_days": 6,
    "additional_leave": 3,
    "adv_days": 4,
    "parental_leave_extra": 2,
    "healthcare_contribution": 4,
    "employee_discount": 2,
    "gym": 2,
    "lunch": 2,
    "team_events": 2,
}

# Per-key regex patterns (case-insensitive, matched against normalized text
# - see normalization.normalize_text). Deliberately word-ish substrings
# rather than tight word-boundary patterns, matching relevance.py's
# reasoning: Dutch compounds freely ("reiskostenvergoeding",
# "opleidingsbudget"), so a plain `in` check on normalized text is more
# robust here than a strict \b-bounded regex.
BENEFIT_PATTERNS: dict[str, list[str]] = {
    # -- mobiliteit ---------------------------------------------------
    "company_vehicle": [
        r"bus van de zaak",
        r"volledig uitgeruste bedrijfsbus",
        r"bedrijfsbus",
        r"servicebus",
        r"servicewagen",
        r"auto van de zaak",
        r"bedrijfsauto",
        r"leaseauto",
        r"lease auto",
    ],
    # Narrower than company_vehicle on purpose: only fires when the text
    # frames the vehicle explicitly as a mobile workshop/toolset, not just
    # "a car/van from work" (that's company_vehicle's job - see the
    # synonym test cases in test_benefits_classify.py).
    "service_van": [
        r"eigen gereedschapsbus",
        r"eigen materiaalbus",
        r"rijdende werkplaats",
        r"mobiele werkplaats",
    ],
    "private_vehicle_use": [
        r"prive gebruik.{0,20}(auto|bus|voertuig)",
        r"(auto|bus|voertuig).{0,20}prive gebruik",
        r"ook prive te gebruiken",
        r"priveritten toegestaan",
    ],
    "fuel_card": [
        r"tankpas",
        r"tankkaart",
        r"brandstofkaart",
    ],
    "travel_allowance": [
        r"reiskosten(?:vergoeding)?",
        r"kilometervergoeding",
        r"woon[- ]werkverkeer",
    ],
    "public_transport_reimbursement": [
        r"ov[- ]vergoeding",
        r"ov[- ]kaart",
        r"openbaar vervoer.{0,20}vergoed",
    ],
    "bicycle_plan": [
        r"fietsplan",
        r"fiets van de zaak",
    ],
    "lease_bike": [
        r"lease ?fiets",
        r"lease ?e-?bike",
    ],
    # -- werktijd en vergoeding ----------------------------------------
    "paid_travel_time": [
        r"reistijd.{0,20}(vergoed|werktijd|betaald)",
        r"reisuren.{0,20}(vergoed|betaald)",
    ],
    "overtime_compensation": [
        r"overwerk(?:toeslag|vergoeding)?",
        r"overwerk wordt (vergoed|uitbetaald|gecompenseerd)",
    ],
    "overtime_rate": [
        r"overwerk.{0,20}\d{1,3}\s*%",
        r"toeslag van \d{1,3}\s*%.{0,20}overwerk",
    ],
    "irregular_hours_allowance": [
        r"onregelmatigheidstoeslag",
        r"\bort\b",
    ],
    "standby_allowance": [
        r"bereikbaarheidsdienst",
        r"consignatie(?:dienst|vergoeding)?",
        r"piket(?:dienst|vergoeding)?",
    ],
    "shift_allowance": [
        r"ploegentoeslag",
        r"ploegendienst",
    ],
    "time_for_time": [
        r"tijd[- ]voor[- ]tijd",
        r"compensatie in vrije tijd",
    ],
    "flexible_hours": [
        r"flexibele werktijden",
        r"flexibele uren",
        r"zelf.{0,15}werktijden.{0,15}bepalen",
    ],
    "parttime_possible": [
        r"parttime mogelijk",
        r"deeltijd mogelijk",
        r"ook in deeltijd",
    ],
    # -- financieel ------------------------------------------------------
    "pension": [
        r"pensioen(?:regeling)?",
    ],
    "thirteenth_month": [
        r"13e maand",
        r"dertiende maand",
    ],
    "holiday_pay": [
        r"vakantiegeld",
        r"vakantietoeslag",
    ],
    "bonus": [
        r"\bbonus(?:regeling)?\b",
    ],
    "performance_bonus": [
        r"prestatiebonus",
        r"resultaatafhankelijke bonus",
    ],
    "signing_bonus": [
        r"teken(?:bonus|premie)",
        r"welkomstbonus",
        r"startbonus",
    ],
    "profit_sharing": [
        r"winstdeling",
        r"winstuitkering",
    ],
    "collective_labour_agreement": [
        r"\bcao\b",
        r"collectieve arbeidsovereenkomst",
    ],
    # -- materiaal ------------------------------------------------------
    "tools": [
        r"gereedschap wordt",
        r"eigen gereedschap(?:koffer|set)?",
        r"volledig gereedschap",
    ],
    "work_clothing": [
        r"werkkleding",
        r"bedrijfskleding",
    ],
    "phone": [
        r"telefoon van de zaak",
        r"bedrijfstelefoon",
        r"mobiele telefoon.{0,20}(beschikbaar|verstrekt)",
    ],
    "laptop": [
        r"laptop van de zaak",
        r"bedrijfslaptop",
    ],
    "tablet": [
        r"tablet van de zaak",
        r"bedrijfstablet",
        r"werktablet",
    ],
    # -- ontwikkeling ------------------------------------------------------
    "training_budget": [
        r"opleidingsbudget",
        r"opleidingsmogelijkheden",
        r"studiekosten(?:vergoeding)?",
    ],
    "paid_training": [
        r"betaalde opleiding",
        r"opleiding.{0,20}(volledig|geheel) vergoed",
    ],
    "internal_academy": [
        r"eigen academy",
        r"interne academie",
        r"bedrijfsacademie",
        r"technische academie",
    ],
    "certifications": [
        r"certificering(?:en)?",
        r"certificaten? behalen",
        r"vapro",
        r"vca(?:-vol)?",
    ],
    "career_growth": [
        r"doorgroeimogelijkheden",
        r"doorgroeien naar",
        r"carriere(?:kansen|mogelijkheden)",
    ],
    "coaching": [
        r"coaching",
        r"persoonlijke begeleiding",
    ],
    "apprenticeship": [
        r"leer[- ]werktraject",
        r"bbl[- ]traject",
        r"leerwerkplek",
    ],
    # -- verlof ------------------------------------------------------
    "vacation_days": [
        r"(\d{1,3})\s*vakantiedagen",
    ],
    "additional_leave": [
        r"extra verlofdagen",
        r"extra vakantiedagen",
    ],
    "adv_days": [
        r"\badv[- ]dagen\b",
        r"arbeidsduurverkorting",
    ],
    "parental_leave_extra": [
        r"aanvullend ouderschapsverlof",
        r"ouderschapsverlof.{0,20}aangevuld",
    ],
    # -- overig ------------------------------------------------------
    "healthcare_contribution": [
        r"bijdrage.{0,20}zorgverzekering",
        r"collectieve zorgverzekering",
    ],
    "employee_discount": [
        r"personeelskorting",
        r"medewerkerskorting",
    ],
    "gym": [
        r"sportabonnement",
        r"fitnessabonnement",
        r"sport(?:en| )vergoed",
    ],
    "lunch": [
        r"gratis lunch",
        r"lunch (?:wordt )?verzorgd",
    ],
    "team_events": [
        r"personeelsuitjes?",
        r"teamuitjes?",
        r"bedrijfsfeest",
    ],
}

# Dutch negation cues checked in a text window immediately before a match
# (see benefits_classify.py::_is_negated). Deliberately short/common words
# only - a wider net (e.g. "minder") would false-positive too often.
NEGATION_CUES: list[str] = ["geen", "niet", "zonder", "exclusief"]
NEGATION_WINDOW_CHARS = 40

# Known Dutch CAO names, used to fill collective_labour_agreement's "name"
# extra when present - falls back to a generic capture (see
# benefits_classify.py) when the text names a CAO not in this list.
KNOWN_CAO_NAMES: list[str] = [
    "Metaal en Techniek",
    "Metaal & Techniek",
    "Metalektro",
    "Motorvoertuigenbedrijf en Tweewielerbedrijf",
    "Groothandel in Bouwmaterialen",
]

# Which of BENEFIT_CATEGORIES' keys read as genuinely SMT-role-specific
# "flexibiliteit" signals for fase 3 - kept separate from the general
# BENEFIT_WEIGHTS because flexibility criteria need to vary per job family
# (e.g. thuiswerken should never weigh heavily for a monteur role, unlike
# an office function). Job-family-specific overrides land in fase 3;
# FLEXIBILITY_KEYS here is just the base signal set both fases share.
FLEXIBILITY_KEYS: list[str] = [
    "flexible_hours",
    "parttime_possible",
    "time_for_time",
    "adv_days",
]
