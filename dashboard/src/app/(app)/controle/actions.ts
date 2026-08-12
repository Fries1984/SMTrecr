"use server";

import { revalidatePath } from "next/cache";
import { createClient } from "@/lib/supabase/server";
import {
  benefitCorrectionSchema,
  excludeVacancySchema,
  manualCorrectionSchema,
} from "@/lib/validation/schemas";
import type { BenefitDetection } from "@/lib/types/database";
import { toMonthlyFte } from "@/lib/utils/salary";

export interface CorrectionState {
  error?: string;
  success?: boolean;
}

/** Marks a vacancy as "not relevant to SMT" - the manual counterpart to
 * the automatic keyword/AI exclusion, for whatever title both of those
 * missed. Optionally saved as a reusable rule_type = 'exclude' rule (see
 * scraper/src/scraper/manual_rules.py) so a re-scrape of the same title
 * never needs this correcting again. */
export async function excludeVacancy(
  _prevState: CorrectionState,
  formData: FormData
): Promise<CorrectionState> {
  const parsed = excludeVacancySchema.safeParse({
    vacancy_id: formData.get("vacancy_id"),
    save_as_rule: formData.get("save_as_rule") === "on",
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ongeldige invoer." };
  }
  const data = parsed.data;
  const originalTitle = String(formData.get("original_title") ?? "");

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const { error: updateError } = await supabase
    .from("vacancies")
    .update({
      classification_status: "excluded",
      excluded_reason: "manual: handmatig uitgesloten via /controle",
      job_family_id: null,
      ai_reason: null,
    })
    .eq("id", data.vacancy_id);

  if (updateError) {
    return { error: "Uitsluiten is mislukt." };
  }

  if (data.save_as_rule && originalTitle) {
    const { error: ruleError } = await supabase.from("manual_classification_rules").insert({
      rule_type: "exclude",
      match_field: "original_title",
      match_value: originalTitle,
      match_operator: "equals",
      created_by: user?.id ?? null,
    });
    if (ruleError) {
      return { error: "Vacature uitgesloten, maar de regel kon niet worden bewaard." };
    }
  }

  revalidatePath("/controle");
  revalidatePath("/vacatures");
  revalidatePath("/dashboard");
  return { success: true };
}

/** Corrects a single benefits_detail[benefit_key] entry from /controle's
 * "Arbeidsvoorwaarden controleren" section. Always writes
 * detection_method="manual" and confidence=1 - a human decision always
 * wins over whatever regex/Gemini found (see
 * scraper/src/scraper/manual_rules.py::apply_benefit_overrides, which
 * enforces the same thing on the scraper side for the reusable rule). */
export async function applyBenefitCorrection(
  _prevState: CorrectionState,
  formData: FormData
): Promise<CorrectionState> {
  const parsed = benefitCorrectionSchema.safeParse({
    vacancy_id: formData.get("vacancy_id"),
    benefit_key: formData.get("benefit_key"),
    offered: formData.get("offered"),
    save_as_rule: formData.get("save_as_rule") === "on",
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ongeldige invoer." };
  }
  const data = parsed.data;
  const originalTitle = String(formData.get("original_title") ?? "");

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const { data: current, error: fetchError } = await supabase
    .from("vacancies")
    .select("benefits_detail")
    .eq("id", data.vacancy_id)
    .maybeSingle();
  if (fetchError || !current) {
    return { error: "Vacature niet gevonden." };
  }

  const override: BenefitDetection = {
    offered: data.offered === "true",
    confidence: 1,
    source_text: null,
    detection_method: "manual",
  };
  const updatedDetail = {
    ...((current.benefits_detail as Record<string, BenefitDetection> | null) ?? {}),
    [data.benefit_key]: override,
  };

  const { error: updateError } = await supabase
    .from("vacancies")
    .update({ benefits_detail: updatedDetail })
    .eq("id", data.vacancy_id);

  if (updateError) {
    return { error: "Opslaan van de correctie is mislukt." };
  }

  if (data.save_as_rule && originalTitle) {
    const { error: ruleError } = await supabase.from("manual_classification_rules").insert({
      rule_type: "benefit_override",
      match_field: "original_title",
      match_value: originalTitle,
      match_operator: "equals",
      benefit_key: data.benefit_key,
      benefit_override: override,
      created_by: user?.id ?? null,
    });
    if (ruleError) {
      return { error: "Correctie opgeslagen, maar de regel kon niet worden bewaard." };
    }
  }

  revalidatePath("/controle");
  revalidatePath("/arbeidsvoorwaarden");
  return { success: true };
}

export async function applyCorrection(
  _prevState: CorrectionState,
  formData: FormData
): Promise<CorrectionState> {
  const parsed = manualCorrectionSchema.safeParse({
    vacancy_id: formData.get("vacancy_id"),
    job_family_id: formData.get("job_family_id") ?? "",
    location_override: formData.get("location_override") ?? "",
    province_override: formData.get("province_override") ?? "",
    salary_min_override: formData.get("salary_min_override") ?? "",
    salary_max_override: formData.get("salary_max_override") ?? "",
    salary_period_override: formData.get("salary_period_override") ?? "",
    salary_not_published: formData.get("salary_not_published") === "on",
    save_as_rule: formData.get("save_as_rule") === "on",
    rule_match_field: formData.get("rule_match_field") ?? "original_title",
    rule_match_operator: formData.get("rule_match_operator") ?? "equals",
  });

  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ongeldige invoer." };
  }

  const data = parsed.data;
  const originalTitle = String(formData.get("original_title") ?? "");
  const vacancyUrl = String(formData.get("vacancy_url") ?? "");
  const companyId = String(formData.get("company_id") ?? "");

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const updates: Record<string, unknown> = {
    classification_status: "manual",
    // A human just reviewed this - any earlier automatic exclusion or AI
    // classification no longer applies, and the reason text would
    // otherwise be stale.
    excluded_reason: null,
    ai_reason: null,
  };
  if (data.job_family_id) updates.job_family_id = data.job_family_id;
  if (data.location_override) updates.location = data.location_override;
  if (data.province_override) updates.province = data.province_override;

  if (data.salary_not_published) {
    updates.salary_published = false;
    updates.salary_min = null;
    updates.salary_max = null;
    updates.salary_period = null;
    updates.salary_min_fte = null;
    updates.salary_max_fte = null;
    updates.salary_period_assumed = false;
  } else if (
    data.salary_min_override !== undefined ||
    data.salary_max_override !== undefined
  ) {
    const { data: current } = await supabase
      .from("vacancies")
      .select("salary_min, salary_max, salary_period")
      .eq("id", data.vacancy_id)
      .maybeSingle();

    const period = data.salary_period_override || current?.salary_period || null;
    const min = data.salary_min_override ?? current?.salary_min ?? null;
    const max = data.salary_max_override ?? current?.salary_max ?? null;

    updates.salary_period = period;
    updates.salary_min = min;
    updates.salary_max = max;
    updates.salary_published = true;
    updates.salary_min_fte = period && min !== null ? toMonthlyFte(min, period) : null;
    updates.salary_max_fte = period && max !== null ? toMonthlyFte(max, period) : null;
    // A human just confirmed this period explicitly - never leave it marked
    // as an unconfirmed assumption.
    updates.salary_period_assumed = false;
  }

  const { error: updateError } = await supabase
    .from("vacancies")
    .update(updates)
    .eq("id", data.vacancy_id);

  if (updateError) {
    return { error: "Opslaan van de correctie is mislukt." };
  }

  if (data.save_as_rule) {
    const ruleMatchValue =
      data.rule_match_field === "vacancy_url"
        ? vacancyUrl
        : data.rule_match_field === "company_id"
          ? companyId
          : originalTitle;

    const rulesToInsert: Record<string, unknown>[] = [];
    if (data.job_family_id) {
      rulesToInsert.push({
        rule_type: "title_to_family",
        match_field: data.rule_match_field,
        match_value: ruleMatchValue,
        match_operator: data.rule_match_operator,
        job_family_id: data.job_family_id,
        created_by: user?.id ?? null,
      });
    }
    if (data.location_override) {
      rulesToInsert.push({
        rule_type: "location_override",
        match_field: data.rule_match_field,
        match_value: ruleMatchValue,
        match_operator: data.rule_match_operator,
        location_override: data.location_override,
        province_override: data.province_override || null,
        created_by: user?.id ?? null,
      });
    }
    if (data.salary_not_published) {
      rulesToInsert.push({
        rule_type: "salary_override",
        match_field: data.rule_match_field,
        match_value: ruleMatchValue,
        match_operator: data.rule_match_operator,
        salary_published_override: false,
        created_by: user?.id ?? null,
      });
    } else if (
      data.salary_min_override !== undefined ||
      data.salary_max_override !== undefined
    ) {
      rulesToInsert.push({
        rule_type: "salary_override",
        match_field: data.rule_match_field,
        match_value: ruleMatchValue,
        match_operator: data.rule_match_operator,
        salary_min_override: data.salary_min_override ?? null,
        salary_max_override: data.salary_max_override ?? null,
        salary_period_override: data.salary_period_override || null,
        salary_published_override: true,
        created_by: user?.id ?? null,
      });
    }

    if (rulesToInsert.length > 0) {
      const { error: ruleError } = await supabase
        .from("manual_classification_rules")
        .insert(rulesToInsert);
      if (ruleError) {
        return { error: "Correctie opgeslagen, maar de regel kon niet worden bewaard." };
      }
    }
  }

  revalidatePath("/controle");
  revalidatePath("/vacatures");
  revalidatePath("/dashboard");
  return { success: true };
}
