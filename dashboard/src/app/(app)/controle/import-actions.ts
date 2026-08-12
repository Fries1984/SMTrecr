"use server";

import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import { revalidatePath } from "next/cache";

const execFileAsync = promisify(execFile);

export interface ImportedVacancy {
  action: "created" | "updated" | "unchanged";
  title: string;
  company_name: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_period: string | null;
  classification_status: string;
  vacancy_url: string;
}

export interface ImportVacancyState {
  error?: string;
  result?: ImportedVacancy;
}

/**
 * Imports exactly one vacancy from a URL a human pasted in (e.g. found by
 * browsing Google Jobs themselves - scraping Google's own search results
 * is against its Terms of Service and unreliable in practice, so that page
 * is never fetched here, only individual links a person chooses to share).
 *
 * Shells out to the Python scraper's one-shot import script and waits for
 * it (unlike the fire-and-forget full-site scrape trigger, a single page
 * fetch+parse is fast enough to await directly). The script only saves the
 * vacancy when the page itself states both a company and a salary; every
 * other outcome comes back as a plain-language reason, never a guess.
 */
export async function importVacancyByUrl(
  _prevState: ImportVacancyState,
  formData: FormData
): Promise<ImportVacancyState> {
  const url = String(formData.get("url") ?? "").trim();
  if (!url) return { error: "Vul een URL in." };
  try {
    new URL(url);
  } catch {
    return { error: "Dit is geen geldige URL." };
  }

  const scraperDir = path.resolve(process.cwd(), process.env.SCRAPER_PROJECT_DIR ?? "../scraper");
  const pythonBin = path.resolve(
    process.cwd(),
    process.env.SCRAPER_PYTHON_BIN ?? "../scraper/.venv/bin/python"
  );

  let stdout = "";
  try {
    const res = await execFileAsync(pythonBin, ["-m", "scraper.import_vacancy", url], {
      cwd: scraperDir,
      env: { ...process.env, PYTHONPATH: path.join(scraperDir, "src") },
      timeout: 30_000,
    });
    stdout = res.stdout;
  } catch (err) {
    // The script only exits non-zero for a usage error (no URL) - it still
    // prints JSON first in every other case, so try that before giving up.
    stdout = (err as { stdout?: string })?.stdout ?? "";
    if (!stdout.trim()) {
      return { error: "Importeren is mislukt (kon het importscript niet uitvoeren)." };
    }
  }

  let parsed: { success: boolean; reason?: string } & Partial<ImportedVacancy>;
  try {
    const lastLine = stdout.trim().split("\n").pop() ?? "{}";
    parsed = JSON.parse(lastLine);
  } catch {
    return { error: "Onverwachte uitvoer van het importscript." };
  }

  if (!parsed.success) {
    return { error: parsed.reason ?? "Importeren is mislukt." };
  }

  revalidatePath("/vacatures");
  revalidatePath("/controle");
  revalidatePath("/concurrenten");
  revalidatePath("/dashboard");
  revalidatePath("/salarisbenchmark");

  return { result: parsed as ImportedVacancy };
}
