import type { SalaryPeriod } from "@/lib/types/database";

const HOURS_PER_MONTH_FTE = (40 * 52) / 12; // ~173.33, gross-per-month basis

/**
 * Mirrors scraper/src/scraper/salary.py's `_to_month_fte` - used when a
 * reviewer manually sets/corrects a salary on /controle, so salary_min_fte /
 * salary_max_fte stay comparable with scraper-parsed values.
 */
export function toMonthlyFte(amount: number, period: SalaryPeriod): number {
  switch (period) {
    case "hour":
      return Math.round(amount * HOURS_PER_MONTH_FTE * 100) / 100;
    case "four_weeks":
      return Math.round(((amount * 13) / 12) * 100) / 100;
    case "month":
      return Math.round(amount * 100) / 100;
    case "year":
      return Math.round((amount / 12) * 100) / 100;
  }
}
