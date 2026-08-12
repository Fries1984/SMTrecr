"""Environment configuration for the scraper. Loaded once at process start."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class ScraperConfig:
    supabase_url: str | None
    supabase_service_role_key: str | None
    request_delay_seconds: float
    user_agent: str
    timeout_seconds: float
    log_level: str
    gemini_api_key: str | None = None
    """Fallback AI classification (see ai_classify.py) - only used for
    vacancy titles the rule-based normalizer/relevance check can't resolve
    on their own. Unset means that fallback is simply skipped."""


def load_config() -> ScraperConfig:
    return ScraperConfig(
        supabase_url=os.environ.get("SUPABASE_URL"),
        supabase_service_role_key=os.environ.get("SUPABASE_SERVICE_ROLE_KEY"),
        request_delay_seconds=float(os.environ.get("SCRAPER_REQUEST_DELAY_SECONDS", "1.0")),
        user_agent=os.environ.get(
            "SCRAPER_USER_AGENT",
            "SMT-Recruitment-Intelligence-Bot/1.0",
        ),
        timeout_seconds=float(os.environ.get("SCRAPER_TIMEOUT_SECONDS", "20")),
        log_level=os.environ.get("SCRAPER_LOG_LEVEL", "INFO"),
        gemini_api_key=os.environ.get("GEMINI_API_KEY"),
    )


CONFIG = load_config()
