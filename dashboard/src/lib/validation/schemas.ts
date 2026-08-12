import { z } from "zod";

export const salaryPeriodSchema = z.enum(["hour", "four_weeks", "month", "year"]);

const optionalAmount = z.preprocess(
  (v) => (v === "" || v === null || v === undefined ? undefined : Number(v)),
  z.number().min(0).optional()
);

export const vacancyFiltersSchema = z.object({
  company_id: z.string().uuid().optional(),
  job_family_id: z.string().uuid().optional(),
  location: z.string().trim().min(1).optional(),
  province: z.string().trim().min(1).optional(),
  salary_published: z.enum(["true", "false"]).optional(),
  min_salary: z.coerce.number().min(0).optional(),
  status: z.enum(["active", "closed", "all"]).default("active"),
  q: z.string().trim().min(1).optional(),
  include_excluded: z.enum(["true", "false"]).default("false"),
});

export type VacancyFilters = z.infer<typeof vacancyFiltersSchema>;

export const companyFormSchema = z.object({
  name: z.string().trim().min(2, "Naam is verplicht (min. 2 tekens)"),
  slug: z
    .string()
    .trim()
    .min(2, "Slug is verplicht")
    .regex(/^[a-z0-9-]+$/, "Alleen kleine letters, cijfers en koppeltekens"),
  website_url: z
    .string()
    .trim()
    .url("Ongeldige URL")
    .optional()
    .or(z.literal("")),
  careers_url: z
    .string()
    .trim()
    .url("Ongeldige URL")
    .optional()
    .or(z.literal("")),
  is_smt: z.coerce.boolean().default(false),
  is_active: z.coerce.boolean().default(true),
  notes: z.string().trim().optional().or(z.literal("")),
});

export type CompanyFormValues = z.infer<typeof companyFormSchema>;

export const manualCorrectionSchema = z
  .object({
    vacancy_id: z.string().uuid(),
    job_family_id: z.string().uuid().optional().or(z.literal("")),
    location_override: z.string().trim().optional().or(z.literal("")),
    province_override: z.string().trim().optional().or(z.literal("")),
    salary_min_override: optionalAmount,
    salary_max_override: optionalAmount,
    salary_period_override: salaryPeriodSchema.optional().or(z.literal("")),
    salary_not_published: z.coerce.boolean().default(false),
    save_as_rule: z.coerce.boolean().default(false),
    rule_match_field: z
      .enum(["original_title", "normalized_title", "vacancy_url", "company_id"])
      .default("original_title"),
    rule_match_operator: z.enum(["equals", "contains", "starts_with"]).default("equals"),
  })
  .refine(
    (data) =>
      data.job_family_id ||
      data.location_override ||
      data.salary_min_override !== undefined ||
      data.salary_max_override !== undefined ||
      data.salary_not_published,
    {
      message: "Kies minimaal 1 correctie (functiegroep, locatie of salaris).",
    }
  )
  .refine(
    (data) =>
      data.salary_min_override === undefined && data.salary_max_override === undefined
        ? true
        : Boolean(data.salary_period_override),
    { message: "Kies een periode (per uur/maand/etc.) bij een salariscorrectie." }
  );

export type ManualCorrectionValues = z.infer<typeof manualCorrectionSchema>;

export const excludeVacancySchema = z.object({
  vacancy_id: z.string().uuid(),
  save_as_rule: z.coerce.boolean().default(false),
});

export type ExcludeVacancyValues = z.infer<typeof excludeVacancySchema>;

export const arbeidsvoorwaardenFiltersSchema = z.object({
  job_family_id: z.string().uuid().optional(),
  company_id: z.string().uuid().optional(),
  province: z.string().trim().min(1).optional(),
  active_only: z.enum(["true", "false"]).default("true"),
  since_days: z.coerce.number().int().min(1).optional(),
});

export type ArbeidsvoorwaardenFilters = z.infer<typeof arbeidsvoorwaardenFiltersSchema>;

export const benefitCorrectionSchema = z.object({
  vacancy_id: z.string().uuid(),
  benefit_key: z.string().min(1),
  offered: z.enum(["true", "false"]),
  save_as_rule: z.coerce.boolean().default(false),
});

export type BenefitCorrectionValues = z.infer<typeof benefitCorrectionSchema>;
