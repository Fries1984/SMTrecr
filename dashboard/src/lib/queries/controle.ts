import type { SupabaseClient } from "@supabase/supabase-js";
import type { BenefitDetection, VacancyWithRelations } from "@/lib/types/database";

const RELATIONS_SELECT =
  "*, companies(id, name, slug, is_smt), job_families(id, name)";

// Below this confidence, a regex/AI benefit detection is worth a human
// glance rather than being trusted outright.
const LOW_BENEFIT_CONFIDENCE = 0.7;
// A vacancy with real description text but literally zero detected
// benefit keys likely means the regex pass missed something, not that the
// posting genuinely mentions nothing - worth a look above this length.
const MIN_TEXT_LENGTH_FOR_MISSING_CATEGORIZATION = 200;

export interface ReviewQueues {
  missingFamily: VacancyWithRelations[];
  unclearSalary: VacancyWithRelations[];
  missingLocation: VacancyWithRelations[];
  excluded: VacancyWithRelations[];
  aiClassified: VacancyWithRelations[];
  duplicateGroups: VacancyWithRelations[][];
}

export async function getReviewQueues(
  supabase: SupabaseClient
): Promise<ReviewQueues> {
  const [
    missingFamilyRes,
    unclearSalaryRes,
    missingLocationRes,
    excludedRes,
    aiClassifiedRes,
    allActiveRes,
  ] = await Promise.all([
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .neq("classification_status", "excluded")
        .is("job_family_id", null)
        .order("last_seen_at", { ascending: false })
        .returns<VacancyWithRelations[]>(),
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .neq("classification_status", "excluded")
        .eq("salary_published", true)
        .is("salary_min_fte", null)
        .order("last_seen_at", { ascending: false })
        .returns<VacancyWithRelations[]>(),
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .neq("classification_status", "excluded")
        .is("location", null)
        .order("last_seen_at", { ascending: false })
        .returns<VacancyWithRelations[]>(),
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .eq("classification_status", "excluded")
        .order("last_seen_at", { ascending: false })
        .returns<VacancyWithRelations[]>(),
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .eq("classification_status", "ai_classified")
        .order("last_seen_at", { ascending: false })
        .returns<VacancyWithRelations[]>(),
      supabase
        .from("vacancies")
        .select(RELATIONS_SELECT)
        .eq("is_active", true)
        .neq("classification_status", "excluded")
        .returns<VacancyWithRelations[]>(),
    ]);

  for (const res of [
    missingFamilyRes,
    unclearSalaryRes,
    missingLocationRes,
    excludedRes,
    aiClassifiedRes,
    allActiveRes,
  ]) {
    if (res.error) throw res.error;
  }

  const groups = new Map<string, VacancyWithRelations[]>();
  for (const vacancy of allActiveRes.data ?? []) {
    const key = `${vacancy.company_id}::${vacancy.content_hash}`;
    const list = groups.get(key) ?? [];
    list.push(vacancy);
    groups.set(key, list);
  }
  const duplicateGroups = Array.from(groups.values()).filter((group) => {
    const distinctUrls = new Set(group.map((v) => v.vacancy_url));
    return distinctUrls.size > 1;
  });

  return {
    missingFamily: missingFamilyRes.data ?? [],
    unclearSalary: unclearSalaryRes.data ?? [],
    missingLocation: missingLocationRes.data ?? [],
    excluded: excludedRes.data ?? [],
    aiClassified: aiClassifiedRes.data ?? [],
    duplicateGroups,
  };
}

export type BenefitFlagReason = "low_confidence" | "conflicting" | "unconfirmed_ai";

export interface BenefitFlag {
  key: string;
  entry: BenefitDetection;
  reasons: BenefitFlagReason[];
}

export interface BenefitReviewItem {
  vacancy: VacancyWithRelations;
  flags: BenefitFlag[];
  /** True when the vacancy has real description/requirements text but
   * benefits_detail is completely empty - the regex pass likely missed
   * something rather than the posting genuinely mentioning nothing. */
  missingCategorization: boolean;
}

/** Vacancies whose arbeidsvoorwaarden-detectie is worth a human look: low
 * confidence, a conflicting positive+negative match, an AI (Gemini)
 * detection not yet confirmed by a reviewer, or real description text with
 * nothing detected at all. Same base filter (`is_active`, not excluded) as
 * every other queue in getReviewQueues above, kept separate because it's
 * evaluated against JSONB content rather than a simple column filter. */
export async function getBenefitReviewQueue(
  supabase: SupabaseClient
): Promise<BenefitReviewItem[]> {
  const { data, error } = await supabase
    .from("vacancies")
    .select(RELATIONS_SELECT)
    .eq("is_active", true)
    .neq("classification_status", "excluded")
    .order("last_seen_at", { ascending: false })
    .returns<VacancyWithRelations[]>();

  if (error) throw error;

  const items: BenefitReviewItem[] = [];
  for (const vacancy of data ?? []) {
    const detail = vacancy.benefits_detail ?? {};
    const flags: BenefitFlag[] = [];

    for (const [key, entry] of Object.entries(detail)) {
      const reasons: BenefitFlagReason[] = [];
      if (entry.confidence < LOW_BENEFIT_CONFIDENCE) reasons.push("low_confidence");
      if (entry.conflicting) reasons.push("conflicting");
      if (entry.detection_method === "gemini") reasons.push("unconfirmed_ai");
      if (reasons.length > 0) flags.push({ key, entry, reasons });
    }

    const textLength =
      (vacancy.description?.length ?? 0) +
      (vacancy.requirements?.length ?? 0) +
      (vacancy.benefits?.length ?? 0);
    const missingCategorization =
      Object.keys(detail).length === 0 && textLength >= MIN_TEXT_LENGTH_FOR_MISSING_CATEGORIZATION;

    if (flags.length > 0 || missingCategorization) {
      items.push({ vacancy, flags, missingCategorization });
    }
  }

  return items;
}
