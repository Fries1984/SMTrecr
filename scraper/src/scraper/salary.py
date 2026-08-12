"""Dutch salary parser.

Recognizes amounts published "per uur", "per vier weken", "per maand" or
"per jaar", keeps the original text/amount, and additionally converts to a
gross-per-month-at-40-hours figure (salary_min_fte / salary_max_fte) so
different periods become comparable across job families and vacancies.

Never invents a number: if no amount is published, salary_published is set
to False and every numeric field stays None.

If an amount is published but the source never states a period, and the
amount falls in a plausible monthly-salary range, the period is defaulted
to "month" with salary_period_assumed=True - callers/UI must treat that
distinctly from a period the source actually stated (see
ParsedSalary.salary_period_assumed).
"""
from __future__ import annotations

import re

from .models import ParsedSalary

HOURS_PER_MONTH_FTE = 40 * 52 / 12  # ~173.33, gross-per-month basis

_PERIOD_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"per\s+uur|p\.?\s*/\s*u\.?\b|per\s+gewerkt\s+uur|uurloon|uursalaris", re.I), "hour"),
    (re.compile(r"per\s+(?:vier|4)\s*weken|per\s+4-weken", re.I), "four_weeks"),
    (re.compile(r"per\s+maand|p\.?\s*/\s*m\.?\b|maandsalaris|maandloon", re.I), "month"),
    (
        re.compile(r"per\s+jaar|op\s+jaarbasis|per\s+annum|jaarsalaris|jaarinkomen", re.I),
        "year",
    ),
]

_AMOUNT = r"\d[\d.,]*(?:(?<=,)-)?"
# Must start with a digit - real-world case (careers.renewi.com, a French
# posting: "30K€ et 33K€, en fonction de..."): with a bare [\d.,]+ start,
# "€, en fonction" let the amount regex match just the trailing "," on its
# own (a lone comma satisfies "one or more of digit/dot/comma"), which then
# crashed parse_dutch_amount instead of simply finding no amount here. The
# trailing (?<=,)- lets the amount swallow a Dutch "round amount" suffix
# like "4.100,-" (no cents) as part of the number. Without it, that dash gets
# left dangling right where the range separator regex also expects a dash
# (e.g. "tussen € 4.100,- en € 5.500,-"), which made the whole range match
# fail and silently fall back to reading only the first amount.

_RANGE_TWO_EURO_RE = re.compile(
    rf"€\s*({_AMOUNT})\s*(?:en|tot|t/m|-|–)\s*€\s*({_AMOUNT})", re.I
)
_RANGE_ONE_EURO_RE = re.compile(
    rf"€\s*({_AMOUNT})\s*(?:en|tot|t/m|-|–)\s*({_AMOUNT})", re.I
)
_SINGLE_EURO_RE = re.compile(rf"€\s*({_AMOUNT})")


def parse_dutch_amount(raw: str) -> float:
    """Parses a Dutch-formatted amount like '3.500', '3.500,50' or '20,50'."""
    s = raw.strip().rstrip(",-").strip()

    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", s):
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+,\d{1,2}", s):
        return float(s.replace(",", "."))
    if re.fullmatch(r"\d+\.\d{1,2}", s):
        return float(s)
    if re.fullmatch(r"\d+", s):
        return float(s)

    cleaned = re.sub(r"[^\d.,]", "", s)
    if not cleaned:
        raise ValueError(f"Cannot parse Dutch amount: {raw!r}")
    cleaned = cleaned.replace(".", "").replace(",", ".")
    return float(cleaned)


def _find_period(text: str, start_index: int, end_index: int) -> str | None:
    """Picks the period keyword closest (by character distance) to the
    matched amount, scanning the whole text rather than a fixed forward
    window. A vacancy commonly mentions a second, unrelated amount+period
    elsewhere (e.g. "een jaarsalaris tussen €45.000 en €61.500 ... een
    vergoeding van €100 per maand") - a forward-only window or a
    first-pattern-type-wins fallback both risk picking that unrelated
    "per maand" over the "jaarsalaris" sitting right next to the actual
    amount, silently turning a yearly figure into a wildly wrong monthly
    one instead of a /12 conversion."""
    best_period: str | None = None
    best_distance: int | None = None
    for pattern, period in _PERIOD_PATTERNS:
        for keyword_match in pattern.finditer(text):
            distance = min(
                abs(keyword_match.start() - end_index),
                abs(keyword_match.end() - start_index),
            )
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_period = period
    return best_period


# A period is only assumed to be "month" within this band: amounts below it
# read more like an hourly/daily rate, amounts above it more like a yearly
# figure someone forgot to label - assuming month there would be more likely
# wrong than useful.
_ASSUMED_MONTH_MIN = 1000
_ASSUMED_MONTH_MAX = 15000


def to_month_fte(amount: float, period: str) -> float:
    if period == "hour":
        return round(amount * HOURS_PER_MONTH_FTE, 2)
    if period == "four_weeks":
        return round(amount * 13 / 12, 2)
    if period == "month":
        return round(amount, 2)
    if period == "year":
        return round(amount / 12, 2)
    raise ValueError(f"Unknown salary period: {period}")


def parse_salary(text: str | None) -> ParsedSalary:
    if not text or not text.strip():
        return ParsedSalary(salary_published=False)

    match = _RANGE_TWO_EURO_RE.search(text)
    if match:
        low = parse_dutch_amount(match.group(1))
        high = parse_dutch_amount(match.group(2))
    else:
        match = _RANGE_ONE_EURO_RE.search(text)
        if match:
            low = parse_dutch_amount(match.group(1))
            high = parse_dutch_amount(match.group(2))
        else:
            match = _SINGLE_EURO_RE.search(text)
            if not match:
                return ParsedSalary(salary_published=False)
            low = high = parse_dutch_amount(match.group(1))

    salary_min, salary_max = (low, high) if low <= high else (high, low)
    period = _find_period(text, match.start(), match.end())
    period_assumed = False

    if period is None and _ASSUMED_MONTH_MIN <= salary_min and salary_max <= _ASSUMED_MONTH_MAX:
        period = "month"
        period_assumed = True

    salary_min_fte = to_month_fte(salary_min, period) if period else None
    salary_max_fte = to_month_fte(salary_max, period) if period else None

    return ParsedSalary(
        salary_min=salary_min,
        salary_max=salary_max,
        salary_period=period,  # type: ignore[arg-type]
        salary_min_fte=salary_min_fte,
        salary_max_fte=salary_max_fte,
        salary_text=text.strip(),
        salary_published=True,
        salary_period_assumed=period_assumed,
    )
