/**
 * Companies with a hand-built, site-specific scraper class (more reliable
 * than the generic fallback). Purely informational for the UI - every
 * company with a careers_url can be scraped via scraper/run.py's
 * GenericScraper fallback, whether or not it's listed here.
 */
export const DEDICATED_SCRAPER_COMPANIES = new Set<string>(["zeppelin-cat"]);

export function hasDedicatedScraper(companySlug: string): boolean {
  return DEDICATED_SCRAPER_COMPANIES.has(companySlug);
}
