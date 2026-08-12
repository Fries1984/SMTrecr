"""Structured arbeidsvoorwaarden (benefits) detection, extracted with
keyword regexes from the vacancy's own text (description + requirements +
the raw benefits field) - the same reliable, never-invents deterministic
pass salary.py and normalization.py use, not an AI guess by default.

`classify_benefits_v2` is the rich engine: for every key in
benefits_taxonomy.BENEFIT_PATTERNS it records a tri-state result (offered
true/false/absent-means-"not mentioned"), a confidence, the matched source
snippet, and how it was detected - see benefits_taxonomy.py's module
docstring for the full contract. A match immediately preceded by a Dutch
negation cue ("geen auto van de zaak") is recorded as `offered: False`, not
dropped or (worse) still read as True.

`classify_benefits` is kept as a thin backward-compatible wrapper around
`classify_benefits_v2` so the 6 original vacancies.benefit_* columns +
vacation_days keep being populated exactly as before - nothing that already
depends on ParsedBenefits needs to change.
"""
from __future__ import annotations

import re

from .benefits_taxonomy import (
    ALL_BENEFIT_KEYS,
    BENEFIT_PATTERNS,
    KNOWN_CAO_NAMES,
    NEGATION_CUES,
    NEGATION_WINDOW_CHARS,
)
from .models import ParsedBenefits
from .salary import parse_dutch_amount

_NEGATION_RE = re.compile(r"\b(?:" + "|".join(NEGATION_CUES) + r")\b", re.I)
_SENTENCE_END_RE = re.compile(r"[.!?\n]")

# A scraped page occasionally contains an unrelated number right before a
# vacation-days phrase gets mentioned elsewhere (garbled HTML extraction) -
# keep only a number in the range a genuine full-time Dutch entitlement
# actually falls in, rather than trusting the regex blindly. Mirrors the
# original benefits_classify.py's vacation-days plausibility check.
_MIN_PLAUSIBLE_VACATION_DAYS = 10
_MAX_PLAUSIBLE_VACATION_DAYS = 40

_AMOUNT_NEAR_RE = re.compile(r"€\s*(\d[\d.,]*(?:(?<=,)-)?)")
_CAO_NAME_RE = re.compile(r"\bcao\b[\s:]+([A-Za-z0-9&,.\-' ]{2,60})", re.I)

_SOURCE_TEXT_BEFORE = 20
_SOURCE_TEXT_AFTER = 40


def _snippet(text: str, start: int, end: int) -> str:
    lo = max(0, start - _SOURCE_TEXT_BEFORE)
    hi = min(len(text), end + _SOURCE_TEXT_AFTER)
    return text[lo:hi].strip()


def _is_negated(text: str, match_start: int) -> bool:
    """A negation cue only counts within the same sentence as the match -
    a "geen"/"niet" several sentences earlier must not suppress an
    unrelated, later, genuinely-positive mention."""
    window_start = max(0, match_start - NEGATION_WINDOW_CHARS)
    window = text[window_start:match_start]
    boundary = None
    for m in _SENTENCE_END_RE.finditer(window):
        boundary = m.end()
    if boundary is not None:
        window = window[boundary:]
    return bool(_NEGATION_RE.search(window))


def _extract_extras(key: str, text: str, match: re.Match[str]) -> dict:
    if key == "vacation_days" or key == "additional_leave" or key == "adv_days":
        if match.groups() and match.group(1) and match.group(1).isdigit():
            days = int(match.group(1))
            if _MIN_PLAUSIBLE_VACATION_DAYS <= days <= _MAX_PLAUSIBLE_VACATION_DAYS:
                return {"days": days}
            return {"implausible": True}
        return {}

    if key == "signing_bonus":
        tail = text[match.end(): match.end() + 60]
        amount_match = _AMOUNT_NEAR_RE.search(tail)
        if amount_match:
            try:
                return {"amount": parse_dutch_amount(amount_match.group(1))}
            except ValueError:
                return {}
        return {}

    if key == "collective_labour_agreement":
        window = text[max(0, match.start() - 10): match.end() + 80]
        for name in KNOWN_CAO_NAMES:
            if name.lower() in window.lower():
                return {"name": name}
        name_match = _CAO_NAME_RE.search(window)
        if name_match:
            return {"name": name_match.group(1).strip(" .,")}
        return {}

    return {}


def classify_benefits_v2(*texts: str | None) -> dict[str, dict]:
    """Combines every given text field and scans it once per known benefit
    key (see benefits_taxonomy.BENEFIT_PATTERNS). A key absent from the
    result means "not mentioned" - never conflated with an explicit
    "offered": false (a detected negation) or "offered": true."""
    combined = " ".join(t for t in texts if t)
    if not combined.strip():
        return {}

    result: dict[str, dict] = {}
    for key in ALL_BENEFIT_KEYS:
        patterns = BENEFIT_PATTERNS.get(key)
        if not patterns:
            continue

        positive_match: re.Match[str] | None = None
        negative_match: re.Match[str] | None = None
        for pattern in patterns:
            for match in re.finditer(pattern, combined, re.I):
                if _is_negated(combined, match.start()):
                    negative_match = negative_match or match
                else:
                    positive_match = positive_match or match
            if positive_match and negative_match:
                break

        if positive_match is None and negative_match is None:
            continue

        conflicting = positive_match is not None and negative_match is not None
        chosen = positive_match if positive_match is not None else negative_match
        assert chosen is not None  # for type checkers - one of the two is set

        entry: dict = {
            "offered": positive_match is not None,
            "confidence": 0.5 if conflicting else (0.85 if positive_match else 0.8),
            "source_text": _snippet(combined, chosen.start(), chosen.end()),
            "detection_method": "regex",
            "conflicting": conflicting,
        }
        extras = _extract_extras(key, combined, chosen)
        entry.update(extras)
        result[key] = entry

    return result


# Legacy key -> new taxonomy key. "benefit_lease_car" maps to the closest
# equivalent in the richer taxonomy (company_vehicle) rather than a 1:1
# renamed key - noted explicitly since it's not a literal name match.
_LEGACY_KEY_MAP: dict[str, str] = {
    "benefit_bonus": "bonus",
    "benefit_travel_allowance": "travel_allowance",
    "benefit_pension": "pension",
    "benefit_training_budget": "training_budget",
    "benefit_lease_car": "company_vehicle",
    "benefit_shift_allowance": "shift_allowance",
}


def legacy_benefits_from_v2(detail: dict[str, dict]) -> ParsedBenefits:
    """Derives the original 6 boolean columns + vacation_days from a rich
    classify_benefits_v2() result, so every existing query/page that reads
    ParsedBenefits keeps working unchanged."""
    kwargs = {
        legacy_key: bool(detail.get(new_key, {}).get("offered"))
        for legacy_key, new_key in _LEGACY_KEY_MAP.items()
    }
    vacation = detail.get("vacation_days", {})
    kwargs["vacation_days"] = vacation.get("days") if vacation.get("offered") else None
    return ParsedBenefits(**kwargs)


def classify_benefits(*texts: str | None) -> ParsedBenefits:
    """Backward-compatible wrapper: same signature/return type as before
    benefits_taxonomy.py existed. Never invents a category the text doesn't
    actually mention."""
    return legacy_benefits_from_v2(classify_benefits_v2(*texts))
