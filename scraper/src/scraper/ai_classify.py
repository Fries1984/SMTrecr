"""AI fallback classification via Gemini.

Only called for whatever the rule-based pipeline genuinely can't resolve
on its own - a title neither the normalizer (normalization.py) nor the
relevance check (relevance.py) can place, a vacancy page with no
extractable location, or a published salary whose period wasn't stated in
a form the regex parser (salary.py) recognizes. See run.py's per-vacancy
loop for exactly where each of these fires. Never the primary classifier:
the deterministic, free, instant rule-based pass always runs first for
every vacancy, so the reliable, already-tuned rules stay authoritative and
this only has to earn its keep on the genuinely ambiguous remainder that
would otherwise sit at "needs_review" (or /controle's other queues)
forever.

Every decision stays fully auditable: the model can only pick from a
fixed, known set of answers (a hallucinated functiegroep name is rejected,
not guessed into existence), and its reasoning is always stored back on
the vacancy (ai_reason / excluded_reason, each prefixed "ai:" where
there's an existing rule-based reason field to share) so a wrong call is
exactly as visible and correctable via /controle as a wrong rule-based one
- never silently trusted.
"""
from __future__ import annotations

import json
import logging
import re
import time

import requests

from .config import CONFIG, ScraperConfig

logger = logging.getLogger(__name__)

# The "lite" tier: no thinking-token overhead, a fraction of the cost of
# gemini-flash/gemini-pro, and every one of these is a single-label pick
# from a fixed, short list - not something that benefits from deep
# reasoning. "-latest" tracks Google's current recommended lite model
# rather than pinning a version that will eventually be retired.
GEMINI_MODEL = "gemini-flash-lite-latest"
GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
)

_REQUEST_TIMEOUT_SECONDS = 20
_MAX_DESCRIPTION_CHARS = 1500

# The free tier caps this model at 15 requests/minute (confirmed via a
# real 429 response's quota message) - spacing consecutive calls at least
# this far apart keeps a backfill script (or a scrape with many uncertain
# vacancies in a row) under that limit instead of just eating 429s.
_MIN_REQUEST_INTERVAL_SECONDS = 4.5
_last_request_at: float | None = None

_DEALER_CONTEXT = (
    "SMT is een Nederlandse dealer in grondverzet-/bouwmachines (zware machines "
    "zoals graafmachines, wielladers, minigravers - vergelijkbaar met een "
    "Caterpillar-dealer): verkoop, service/onderhoud, verhuur en onderdelen van "
    "dit soort machines."
)


def _throttle() -> None:
    global _last_request_at
    if _last_request_at is not None:
        remaining = _MIN_REQUEST_INTERVAL_SECONDS - (time.monotonic() - _last_request_at)
        if remaining > 0:
            time.sleep(remaining)
    _last_request_at = time.monotonic()


def _retry_delay_seconds(exc: requests.exceptions.HTTPError) -> float | None:
    """Gemini's 429 body names an exact wait ("Please retry in 25.9s.") -
    use it when present instead of guessing a fixed backoff."""
    try:
        message = exc.response.json()["error"]["message"]
    except Exception:
        return None
    match = re.search(r"retry in ([\d.]+)s", message)
    return float(match.group(1)) if match else None


def _call_gemini(prompt: str, response_schema: dict, config: ScraperConfig | None) -> dict | None:
    """Shared request/parse/error-handling for every AI fallback below.
    Returns the parsed JSON object, or None (never raises) on any failure -
    no API key configured, a network/HTTP error, or a malformed response -
    so a fallback failure always just leaves things exactly as they were.

    Retries exactly once on a 429 (rate limit), honoring the server's own
    suggested wait - everything else (a real error, a second 429) gives up
    and returns None rather than risking a long hang.
    """
    config = config or CONFIG
    if not config.gemini_api_key:
        return None

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }

    for attempt in range(2):
        _throttle()
        try:
            response = requests.post(
                GEMINI_URL,
                params={"key": config.gemini_api_key},
                json=payload,
                timeout=_REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except requests.exceptions.HTTPError as exc:
            if attempt == 0 and exc.response is not None and exc.response.status_code == 429:
                delay = _retry_delay_seconds(exc) or _MIN_REQUEST_INTERVAL_SECONDS
                logger.info("Gemini rate limit hit, retrying in %.1fs", delay)
                time.sleep(delay)
                continue
            logger.exception("Gemini request failed")
            return None
        except Exception:
            logger.exception("Gemini request failed")
            return None
    return None


# -- functiegroep + relevantie -------------------------------------------

_FAMILY_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "decision": {"type": "STRING", "enum": ["family", "excluded", "unknown"]},
        "family_name": {"type": "STRING", "nullable": True},
        "reason": {"type": "STRING"},
    },
    "required": ["decision", "reason"],
}

_FAMILY_PROMPT_TEMPLATE = """Je classificeert een vacaturetitel voor SMT. {context}

Titel: {title}
Omschrijving: {description}

Kies EXACT een van deze functiegroepen als de titel daar goed bij past (decision="family", en de EXACTE naam in family_name):
{family_list}

Antwoord met decision="excluded" als de functie duidelijk niets met de kernactiviteiten van een machine-dealer te maken heeft (bijvoorbeeld: IT, HR, marketing, financien, algemeen kantoorwerk, chauffeurs, logistiek/magazijn buiten onderdelen, bouwvakberoepen die geen machineonderhoud zijn).

Antwoord met decision="unknown" als je het echt niet met vertrouwen kunt bepalen - gok nooit, "unknown" is een prima antwoord.

Geef altijd een korte reden (max 1 zin, in het Nederlands)."""


class AIClassification:
    def __init__(self, decision: str, family_name: str | None, reason: str) -> None:
        self.decision = decision
        """"family" or "excluded" - "unknown" is never returned from
        classify_with_ai(); it comes back as None instead, so callers only
        ever have to handle an affirmative decision or nothing at all."""
        self.family_name = family_name
        self.reason = reason


def classify_with_ai(
    title: str,
    description: str | None,
    job_family_names: list[str],
    config: ScraperConfig | None = None,
) -> AIClassification | None:
    """Returns None on any failure, an "unknown" decision, or a
    hallucinated family_name not in job_family_names - a fallback failure
    just leaves the vacancy exactly where it was: needs_review."""
    prompt = _FAMILY_PROMPT_TEMPLATE.format(
        context=_DEALER_CONTEXT,
        title=title,
        description=(description or "(geen)")[:_MAX_DESCRIPTION_CHARS],
        family_list="\n".join(f"- {name}" for name in job_family_names),
    )
    parsed = _call_gemini(prompt, _FAMILY_RESPONSE_SCHEMA, config)
    if parsed is None:
        return None

    decision = parsed.get("decision")
    reason = str(parsed.get("reason") or "").strip()
    family_name = parsed.get("family_name")

    if decision == "family":
        if family_name not in job_family_names:
            logger.warning(
                "AI returned family_name %r for %r, not in the known list - ignoring",
                family_name,
                title,
            )
            return None
        if not reason:
            return None
        return AIClassification("family", family_name, reason)

    if decision == "excluded":
        if not reason:
            return None
        return AIClassification("excluded", None, reason)

    return None  # "unknown", or anything unexpected - never guess


# -- locatie -----------------------------------------------------------

_LOCATION_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "decision": {"type": "STRING", "enum": ["found", "unknown"]},
        "location": {"type": "STRING", "nullable": True},
        "reason": {"type": "STRING"},
    },
    "required": ["decision", "reason"],
}

_LOCATION_PROMPT_TEMPLATE = """Je zoekt de werklocatie (plaatsnaam) van een vacature. {context}

Titel: {title}
Omschrijving: {description}

Antwoord met decision="found" en de plaatsnaam EXACT zoals die in de tekst staat (decision="found", plaatsnaam in "location") als de tekst een concrete plaats noemt waar het werk plaatsvindt. Verzin nooit een plaats die niet letterlijk in de tekst staat.

Antwoord met decision="unknown" als er geen concrete plaatsnaam in de tekst staat.

Geef altijd een korte reden (max 1 zin, in het Nederlands)."""


class AILocationResult:
    def __init__(self, location: str, reason: str) -> None:
        self.location = location
        self.reason = reason


def extract_location_with_ai(
    title: str,
    description: str | None,
    config: ScraperConfig | None = None,
) -> AILocationResult | None:
    """Only meant to be called when the rule-based scrapers found no
    location at all. Trusts the model to quote a place name literally
    present in the given text, never to invent one - still just a text
    extraction, not knowledge the model is expected to have on its own.
    Returns None on any failure or "unknown"."""
    prompt = _LOCATION_PROMPT_TEMPLATE.format(
        context=_DEALER_CONTEXT,
        title=title,
        description=(description or "(geen)")[:_MAX_DESCRIPTION_CHARS],
    )
    parsed = _call_gemini(prompt, _LOCATION_RESPONSE_SCHEMA, config)
    if parsed is None:
        return None

    decision = parsed.get("decision")
    reason = str(parsed.get("reason") or "").strip()
    location = str(parsed.get("location") or "").strip()

    if decision == "found" and location and reason:
        return AILocationResult(location, reason)
    return None


# -- salarisperiode -----------------------------------------------------------

_SALARY_PERIOD_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "decision": {"type": "STRING", "enum": ["period", "unknown"]},
        "period": {
            "type": "STRING",
            "enum": ["hour", "four_weeks", "month", "year"],
            "nullable": True,
        },
        "reason": {"type": "STRING"},
    },
    "required": ["decision", "reason"],
}

_SALARY_PERIOD_PROMPT_TEMPLATE = """Een vacaturetekst noemt een salarisbedrag, maar de periode (per uur/4 weken/maand/jaar) kon niet automatisch met een simpele tekstregel worden bepaald. {context}

Salaristekst zoals gepubliceerd: {salary_text}
Bedrag (laag): {salary_min}
Bedrag (hoog): {salary_max}

Bepaal, puur op basis van de context in de tekst (bijv. de grootte van het bedrag, woorden als "fulltime"/"40 uur", of een periode-aanduiding die niet letterlijk "per uur/maand/jaar" is), welke periode het meest waarschijnlijk is.

Verzin NOOIT een nieuw bedrag - je bepaalt alleen de periode bij de gegeven bedragen.

Antwoord met decision="period" en de periode in "period" als je dit met redelijk vertrouwen kunt bepalen.
Antwoord met decision="unknown" als de tekst geen bruikbare aanwijzing geeft - gok nooit.

Geef altijd een korte reden (max 1 zin, in het Nederlands)."""


class AISalaryPeriodResult:
    def __init__(self, period: str, reason: str) -> None:
        self.period = period
        """One of "hour"/"four_weeks"/"month"/"year"."""
        self.reason = reason


_VALID_SALARY_PERIODS = {"hour", "four_weeks", "month", "year"}


def determine_salary_period_with_ai(
    salary_text: str | None,
    salary_min: float | None,
    salary_max: float | None,
    config: ScraperConfig | None = None,
) -> AISalaryPeriodResult | None:
    """Only meant to be called when salary.py already found an amount but
    couldn't determine its period. Never asked to (and never allowed to)
    invent or adjust the amount itself - purely a period pick for numbers
    the regex parser already extracted. Returns None on any failure or
    "unknown"."""
    prompt = _SALARY_PERIOD_PROMPT_TEMPLATE.format(
        context=_DEALER_CONTEXT,
        salary_text=salary_text or "(geen)",
        salary_min=salary_min,
        salary_max=salary_max,
    )
    parsed = _call_gemini(prompt, _SALARY_PERIOD_RESPONSE_SCHEMA, config)
    if parsed is None:
        return None

    decision = parsed.get("decision")
    reason = str(parsed.get("reason") or "").strip()
    period = parsed.get("period")

    if decision == "period" and period in _VALID_SALARY_PERIODS and reason:
        return AISalaryPeriodResult(period, reason)
    return None


# -- arbeidsvoorwaarden (benefits) ---------------------------------------

# Only the categories that read as genuinely hard for a regex to catch
# reliably (soft/narrative phrasing, no fixed keyword) - and only ever ONE
# combined call per vacancy, never one call per key: at
# ai_classify.py's 4.5s throttle, per-key calls across ~50 categories would
# make a single vacancy's fallback take minutes. See
# run.py::_needs_ai_fallback for the same one-call-per-vacancy discipline
# applied to functiegroep/locatie/salarisperiode.
BENEFIT_AI_FALLBACK_KEYS: list[str] = [
    "flexible_hours",
    "career_growth",
    "coaching",
    "profit_sharing",
    "adv_days",
]

_BENEFITS_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        key: {
            "type": "OBJECT",
            "properties": {
                "offered": {"type": "STRING", "enum": ["yes", "no", "unknown"]},
                "reason": {"type": "STRING"},
            },
            "required": ["offered", "reason"],
        }
        for key in BENEFIT_AI_FALLBACK_KEYS
    },
    "required": BENEFIT_AI_FALLBACK_KEYS,
}

_BENEFITS_PROMPT_TEMPLATE = """Je beoordeelt een vacaturetekst op een paar specifieke arbeidsvoorwaarden die lastig met simpele trefwoorden te herkennen zijn. {context}

Titel: {title}
Omschrijving: {description}

Beoordeel voor elk van de volgende categorieen of de tekst dit aanbiedt:
- flexible_hours: flexibele werktijden / zelf werktijden (mede)bepalen
- career_growth: concrete doorgroeimogelijkheden binnen het bedrijf
- coaching: persoonlijke coaching of begeleiding als arbeidsvoorwaarde
- profit_sharing: winstdeling of winstuitkering
- adv_days: ADV-dagen / arbeidsduurverkorting

Voor elke categorie: antwoord "yes" als de tekst dit duidelijk aanbiedt, "no" als de tekst dit expliciet uitsluit of ontkent, "unknown" als de tekst er simpelweg niets over zegt. Gok nooit "yes" of "no" als de tekst er geen concrete aanwijzing voor geeft - "unknown" is dan het juiste antwoord.

Geef voor elke categorie een korte reden (max 1 zin, in het Nederlands)."""


def suggest_benefits_with_ai(
    title: str,
    description: str | None,
    config: ScraperConfig | None = None,
) -> dict[str, dict] | None:
    """One combined Gemini call covering BENEFIT_AI_FALLBACK_KEYS. Returns a
    dict shaped like classify_benefits_v2()'s per-key entries (offered/
    confidence/source_text/detection_method="gemini"), containing only the
    keys the model answered "yes"/"no" for - "unknown" categories are
    omitted entirely (stays "not mentioned", never guessed). Returns None
    on any failure, exactly like the other AI fallbacks."""
    prompt = _BENEFITS_PROMPT_TEMPLATE.format(
        context=_DEALER_CONTEXT,
        title=title,
        description=(description or "(geen)")[:_MAX_DESCRIPTION_CHARS],
    )
    parsed = _call_gemini(prompt, _BENEFITS_RESPONSE_SCHEMA, config)
    if parsed is None:
        return None

    result: dict[str, dict] = {}
    for key in BENEFIT_AI_FALLBACK_KEYS:
        entry = parsed.get(key)
        if not isinstance(entry, dict):
            continue
        offered = entry.get("offered")
        reason = str(entry.get("reason") or "").strip()
        if offered not in ("yes", "no") or not reason:
            continue  # "unknown", or a malformed entry - never guess
        result[key] = {
            "offered": offered == "yes",
            "confidence": 0.6,
            "source_text": reason,
            "detection_method": "gemini",
            "conflicting": False,
        }
    return result or None
