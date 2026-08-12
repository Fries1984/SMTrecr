"use server";

import { spawn } from "node:child_process";
import { existsSync, mkdirSync, openSync } from "node:fs";
import path from "node:path";
import { revalidatePath } from "next/cache";
import { createClient } from "@/lib/supabase/server";
import { hasDedicatedScraper } from "@/lib/scrapers";
import { companyFormSchema } from "@/lib/validation/schemas";

export interface StartScrapeState {
  error?: string;
  message?: string;
}

// This spawns a local sibling process (the Python scraper) and only makes
// sense when the dashboard and scraper run on the same machine, as
// documented in the README - not for serverless deployment. Next.js warns
// at build time that this dynamic fs path causes output-file tracing to
// include the whole project; harmless for a `next start` on one machine,
// but worth knowing about before deploying this route serverlessly.
function resolveScraperPaths() {
  const scraperDir = path.resolve(process.cwd(), process.env.SCRAPER_PROJECT_DIR ?? "../scraper");
  const pythonBin = path.resolve(
    process.cwd(),
    process.env.SCRAPER_PYTHON_BIN ?? "../scraper/.venv/bin/python"
  );
  return { scraperDir, pythonBin };
}

function spawnScraper(args: string[], logLabel: string): { logPath: string } | { error: string } {
  const { scraperDir, pythonBin } = resolveScraperPaths();

  if (!existsSync(pythonBin)) {
    return {
      error: `Python-interpreter niet gevonden op ${pythonBin}. Controleer SCRAPER_PYTHON_BIN in .env.local.`,
    };
  }

  const logsDir = path.join(scraperDir, "logs");
  mkdirSync(logsDir, { recursive: true });
  const logPath = path.join(
    logsDir,
    `scrape-${logLabel}-${new Date().toISOString().replace(/[:.]/g, "-")}.log`
  );
  const logFd = openSync(logPath, "a");

  try {
    const child = spawn(pythonBin, ["-m", "scraper.run", ...args], {
      cwd: scraperDir,
      env: { ...process.env, PYTHONPATH: path.join(scraperDir, "src") },
      detached: true,
      stdio: ["ignore", logFd, logFd],
    });
    child.unref();
  } catch {
    return { error: "Starten van de scraper is mislukt." };
  }

  return { logPath };
}

/**
 * Spawns the Python scraper as a separate, detached process, identified by
 * the company's slug. A company with a dedicated scraper class
 * (scraper/run.py's SITE_SCRAPERS) uses it; any other company with a
 * careers_url falls back to GenericScraper - so this works for any company
 * added here, not just pre-registered ones.
 *
 * The scraper reads its own scraper/.env for Supabase credentials
 * (including the service-role key) - that secret never enters the Next.js
 * process, only a shell command with a company slug does.
 *
 * A scrape takes tens of seconds; this returns immediately once the process
 * has started. Progress/results land in scrape_runs, visible after a
 * refresh of this page.
 */
export async function startScrape(
  _prevState: StartScrapeState,
  formData: FormData
): Promise<StartScrapeState> {
  const companySlug = String(formData.get("company_slug") ?? "");
  if (!companySlug) {
    return { error: "Onbekend bedrijf." };
  }

  const supabase = await createClient();
  const { data: company } = await supabase
    .from("companies")
    .select("slug, careers_url")
    .eq("slug", companySlug)
    .maybeSingle();

  if (!company) {
    return { error: "Bedrijf niet gevonden." };
  }
  if (!company.careers_url && !hasDedicatedScraper(companySlug)) {
    return {
      error: "Dit bedrijf heeft geen vacaturepagina-URL. Vul deze eerst in via 'Bewerken'.",
    };
  }

  const result = spawnScraper([companySlug], companySlug);
  if ("error" in result) return { error: result.error };

  revalidatePath("/concurrenten");
  return {
    message: `Scrape gestart voor ${companySlug}. Dit duurt doorgaans 30-60 seconden - ververs deze pagina om de status te zien. Log: ${result.logPath}`,
  };
}

/**
 * Scrapes every active company with a usable scraper in one background
 * process (scraper/run.py's `--all` flag) - sequential on the Python side,
 * so it respects each site's own rate limit rather than hammering everything
 * in parallel. Can take several minutes for many companies; this still
 * returns immediately, same fire-and-forget pattern as a single scrape.
 */
export async function startScrapeAll(
  _prevState: StartScrapeState,
  _formData: FormData
): Promise<StartScrapeState> {
  const result = spawnScraper(["--all"], "all");
  if ("error" in result) return { error: result.error };

  revalidatePath("/concurrenten");
  return {
    message: `Scrape gestart voor alle concurrenten. Dit kan enkele minuten duren - ververs deze pagina om de status per bedrijf te zien. Log: ${result.logPath}`,
  };
}

export interface CompanyFormState {
  error?: string;
  success?: boolean;
}

export async function createCompany(
  _prevState: CompanyFormState,
  formData: FormData
): Promise<CompanyFormState> {
  const parsed = companyFormSchema.safeParse({
    name: formData.get("name"),
    slug: formData.get("slug"),
    website_url: formData.get("website_url") ?? "",
    careers_url: formData.get("careers_url") ?? "",
    is_smt: formData.get("is_smt") === "on",
    is_active: true,
    notes: formData.get("notes") ?? "",
  });

  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ongeldige invoer." };
  }

  const supabase = await createClient();
  const { error } = await supabase.from("companies").insert({
    name: parsed.data.name,
    slug: parsed.data.slug,
    website_url: parsed.data.website_url || null,
    careers_url: parsed.data.careers_url || null,
    is_smt: parsed.data.is_smt,
    is_active: parsed.data.is_active,
    notes: parsed.data.notes || null,
  });

  if (error) {
    return {
      error: error.code === "23505" ? "Naam of slug bestaat al." : "Aanmaken is mislukt.",
    };
  }

  revalidatePath("/concurrenten");
  return { success: true };
}

export async function updateCompany(
  _prevState: CompanyFormState,
  formData: FormData
): Promise<CompanyFormState> {
  const companyId = String(formData.get("company_id") ?? "");
  if (!companyId) return { error: "Onbekend bedrijf." };

  const parsed = companyFormSchema.safeParse({
    name: formData.get("name"),
    slug: formData.get("slug"),
    website_url: formData.get("website_url") ?? "",
    careers_url: formData.get("careers_url") ?? "",
    is_smt: formData.get("is_smt") === "on",
    is_active: true,
    notes: formData.get("notes") ?? "",
  });

  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? "Ongeldige invoer." };
  }

  const supabase = await createClient();
  const { error } = await supabase
    .from("companies")
    .update({
      name: parsed.data.name,
      slug: parsed.data.slug,
      website_url: parsed.data.website_url || null,
      careers_url: parsed.data.careers_url || null,
      is_smt: parsed.data.is_smt,
      notes: parsed.data.notes || null,
    })
    .eq("id", companyId);

  if (error) {
    return {
      error: error.code === "23505" ? "Naam of slug bestaat al." : "Opslaan is mislukt.",
    };
  }

  revalidatePath("/concurrenten");
  revalidatePath("/vacatures");
  return { success: true };
}

export async function toggleCompanyActive(companyId: string, isActive: boolean) {
  const supabase = await createClient();
  await supabase.from("companies").update({ is_active: isActive }).eq("id", companyId);
  revalidatePath("/concurrenten");
}

export interface DeleteCompanyResult {
  error?: string;
}

/**
 * Deletes a company. company_id has ON DELETE CASCADE on both vacancies
 * and scrape_runs, so this also removes all of that company's vacancy
 * history - irreversible, confirmed client-side before this is called.
 * SMT itself can never be deleted here (it would break the whole platform).
 */
export async function deleteCompany(companyId: string): Promise<DeleteCompanyResult> {
  const supabase = await createClient();

  const { data: company } = await supabase
    .from("companies")
    .select("is_smt")
    .eq("id", companyId)
    .maybeSingle();

  if (!company) return { error: "Bedrijf niet gevonden." };
  if (company.is_smt) return { error: "SMT Netherlands kan niet verwijderd worden." };

  const { error } = await supabase.from("companies").delete().eq("id", companyId);
  if (error) return { error: "Verwijderen is mislukt." };

  revalidatePath("/concurrenten");
  revalidatePath("/vacatures");
  revalidatePath("/dashboard");
  revalidatePath("/functies");
  revalidatePath("/salarisbenchmark");
  revalidatePath("/controle");
  return {};
}
