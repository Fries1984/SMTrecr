/**
 * TypeScript mirror of scraper/src/scraper/benefits_taxonomy.py - keys and
 * category grouping must stay in sync with that file (the Python side is
 * the single source of truth for detection; this side only needs the
 * category structure + Dutch display labels for filters/matrix columns).
 * There is no shared codegen between the two projects, so a change to one
 * requires updating the other by hand.
 */

export const BENEFIT_CATEGORIES: Record<string, string[]> = {
  mobiliteit: [
    "company_vehicle",
    "service_van",
    "private_vehicle_use",
    "fuel_card",
    "travel_allowance",
    "public_transport_reimbursement",
    "bicycle_plan",
    "lease_bike",
  ],
  werktijd_en_vergoeding: [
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
  financieel: [
    "pension",
    "thirteenth_month",
    "holiday_pay",
    "bonus",
    "performance_bonus",
    "signing_bonus",
    "profit_sharing",
    "collective_labour_agreement",
  ],
  materiaal: ["tools", "work_clothing", "phone", "laptop", "tablet"],
  ontwikkeling: [
    "training_budget",
    "paid_training",
    "internal_academy",
    "certifications",
    "career_growth",
    "coaching",
    "apprenticeship",
  ],
  verlof: ["vacation_days", "additional_leave", "adv_days", "parental_leave_extra"],
  overig: ["healthcare_contribution", "employee_discount", "gym", "lunch", "team_events"],
};

export const CATEGORY_LABELS: Record<string, string> = {
  mobiliteit: "Mobiliteit",
  werktijd_en_vergoeding: "Werktijd en vergoeding",
  financieel: "Financieel",
  materiaal: "Materiaal",
  ontwikkeling: "Ontwikkeling",
  verlof: "Verlof",
  overig: "Overig",
};

export const BENEFIT_LABELS: Record<string, string> = {
  company_vehicle: "Auto/bus van de zaak",
  service_van: "Servicewagen (mobiele werkplaats)",
  private_vehicle_use: "Privégebruik voertuig",
  fuel_card: "Tankpas",
  travel_allowance: "Reiskostenvergoeding",
  public_transport_reimbursement: "OV-vergoeding",
  bicycle_plan: "Fietsplan",
  lease_bike: "Leasefiets",
  paid_travel_time: "Betaalde reistijd",
  overtime_compensation: "Overwerkvergoeding",
  overtime_rate: "Overwerktoeslagpercentage",
  irregular_hours_allowance: "Onregelmatigheidstoeslag",
  standby_allowance: "Bereikbaarheids-/piketvergoeding",
  shift_allowance: "Ploegentoeslag",
  time_for_time: "Tijd-voor-tijd",
  flexible_hours: "Flexibele werktijden",
  parttime_possible: "Parttime mogelijk",
  pension: "Pensioenregeling",
  thirteenth_month: "13e maand",
  holiday_pay: "Vakantiegeld",
  bonus: "Bonus",
  performance_bonus: "Prestatiebonus",
  signing_bonus: "Tekenbonus",
  profit_sharing: "Winstdeling",
  collective_labour_agreement: "CAO",
  tools: "Gereedschap",
  work_clothing: "Werkkleding",
  phone: "Telefoon van de zaak",
  laptop: "Laptop van de zaak",
  tablet: "Tablet van de zaak",
  training_budget: "Opleidingsbudget",
  paid_training: "Betaalde opleiding",
  internal_academy: "Interne academie",
  certifications: "Certificering",
  career_growth: "Doorgroeimogelijkheden",
  coaching: "Coaching",
  apprenticeship: "Leer-werktraject",
  vacation_days: "Vakantiedagen",
  additional_leave: "Extra verlofdagen",
  adv_days: "ADV-dagen",
  parental_leave_extra: "Aanvullend ouderschapsverlof",
  healthcare_contribution: "Bijdrage zorgverzekering",
  employee_discount: "Personeelskorting",
  gym: "Sportabonnement",
  lunch: "Lunch",
  team_events: "Personeelsuitjes",
};

export const ALL_BENEFIT_KEYS: string[] = Object.values(BENEFIT_CATEGORIES).flat();

/** Keys where senioriteitsfilter-achtige job-family nuance matters most for
 * SMT's monteur/technicus doelgroep - not used for filtering, just to
 * pre-select a sensible default set of columns on a narrow screen. Kept
 * here (not computed) so it stays an explicit, reviewable choice. */
export const CORE_MATRIX_KEYS: string[] = [
  "company_vehicle",
  "travel_allowance",
  "paid_travel_time",
  "overtime_compensation",
  "shift_allowance",
  "pension",
  "training_budget",
  "bonus",
  "collective_labour_agreement",
  "vacation_days",
];
