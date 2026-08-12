import { createClient } from "@/lib/supabase/server";
import { getReviewQueues, getBenefitReviewQueue } from "@/lib/queries/controle";
import { getJobFamilies } from "@/lib/queries/job-families";
import { CorrectionForm } from "./correction-form";
import { ExcludeButton } from "./exclude-button";
import { ImportVacancyForm } from "./import-vacancy-form";
import { BenefitCorrectionForm } from "./benefit-correction-form";
import type { VacancyWithRelations } from "@/lib/types/database";

export const dynamic = "force-dynamic";

export default async function ControlePage() {
  const supabase = await createClient();
  const [queues, jobFamilies, benefitReviewItems] = await Promise.all([
    getReviewQueues(supabase),
    getJobFamilies(supabase),
    getBenefitReviewQueue(supabase),
  ]);

  const sections: { title: string; description: string; items: VacancyWithRelations[] }[] = [
    {
      title: "Zonder functiegroep",
      description: "Titel kon niet automatisch worden gekoppeld aan een functiegroep.",
      items: queues.missingFamily,
    },
    {
      title: "Onduidelijk salaris",
      description: "Er is een bedrag gevonden, maar de periode kon niet worden bepaald.",
      items: queues.unclearSalary,
    },
    {
      title: "Ontbrekende locatie",
      description: "Geen locatie op de vacaturepagina gevonden.",
      items: queues.missingLocation,
    },
  ];

  const totalReview =
    sections.reduce((sum, s) => sum + s.items.length, 0) +
    queues.duplicateGroups.length +
    benefitReviewItems.length;

  return (
    <div className="flex flex-col gap-8">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Controle</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          {totalReview} item{totalReview === 1 ? "" : "s"} die handmatige aandacht nodig hebben.
          Correcties worden direct toegepast en kunnen als regel worden bewaard voor toekomstige
          scrapes.
        </p>
      </div>

      <ImportVacancyForm />

      {sections.map((section) => (
        <section key={section.title} className="flex flex-col gap-3">
          <div>
            <h2 className="text-base font-semibold text-(--text-primary)">
              {section.title} ({section.items.length})
            </h2>
            <p className="text-sm text-(--text-muted)">{section.description}</p>
          </div>
          {section.items.length === 0 ? (
            <p className="text-sm text-(--text-muted)">Niets om te controleren.</p>
          ) : (
            <div className="flex flex-col gap-3">
              {section.items.map((vacancy) => (
                <div
                  key={vacancy.id}
                  className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <a
                      href={vacancy.vacancy_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-medium text-(--text-primary) hover:underline"
                    >
                      {vacancy.original_title}
                    </a>
                    <span className="text-sm text-(--text-muted)">
                      {vacancy.companies?.name} &middot; {vacancy.location ?? "geen locatie"}
                    </span>
                  </div>
                  <div className="mt-3 flex flex-col gap-2">
                    <CorrectionForm vacancy={vacancy} jobFamilies={jobFamilies} />
                    <ExcludeButton vacancyId={vacancy.id} originalTitle={vacancy.original_title} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      ))}

      <section className="flex flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold text-(--text-primary)">
            Automatisch uitgesloten ({queues.excluded.length})
          </h2>
          <p className="text-sm text-(--text-muted)">
            Vacatures die op trefwoord zijn herkend als niet-relevant voor SMT (bijv. IT,
            marketing, HR bij een concurrent) en daarom nergens anders in het dashboard worden
            getoond. Klopt dat niet voor een vacature hieronder, wijs dan handmatig een
            functiegroep toe - dat overschrijft de uitsluiting direct en voor toekomstige scrapes.
          </p>
        </div>
        {queues.excluded.length === 0 ? (
          <p className="text-sm text-(--text-muted)">Niets automatisch uitgesloten.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {queues.excluded.map((vacancy) => (
              <div
                key={vacancy.id}
                className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <a
                    href={vacancy.vacancy_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-(--text-primary) hover:underline"
                  >
                    {vacancy.original_title}
                  </a>
                  <span className="text-sm text-(--text-muted)">
                    {vacancy.companies?.name}
                    {vacancy.excluded_reason ? ` · trefwoord "${vacancy.excluded_reason}"` : ""}
                  </span>
                </div>
                <div className="mt-3">
                  <CorrectionForm vacancy={vacancy} jobFamilies={jobFamilies} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="flex flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold text-(--text-primary)">
            AI-classificaties ({queues.aiClassified.length})
          </h2>
          <p className="text-sm text-(--text-muted)">
            Functiegroep bepaald door Gemini, omdat de regels (functietitel-matching) er niet
            uitkwamen. Wordt overal normaal getoond, net als een automatische classificatie -
            hieronder alleen ter controle. Klopt de functiegroep niet, wijs dan handmatig de
            juiste toe.
          </p>
        </div>
        {queues.aiClassified.length === 0 ? (
          <p className="text-sm text-(--text-muted)">Nog geen AI-classificaties.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {queues.aiClassified.map((vacancy) => (
              <div
                key={vacancy.id}
                className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <a
                    href={vacancy.vacancy_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-(--text-primary) hover:underline"
                  >
                    {vacancy.original_title}
                  </a>
                  <span className="text-sm text-(--text-muted)">
                    {vacancy.companies?.name} &middot; {vacancy.job_families?.name}
                    {vacancy.ai_reason ? ` · ${vacancy.ai_reason}` : ""}
                  </span>
                </div>
                <div className="mt-3 flex flex-col gap-2">
                  <CorrectionForm vacancy={vacancy} jobFamilies={jobFamilies} />
                  <ExcludeButton vacancyId={vacancy.id} originalTitle={vacancy.original_title} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="flex flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold text-(--text-primary)">
            Mogelijke dubbele records ({queues.duplicateGroups.length})
          </h2>
          <p className="text-sm text-(--text-muted)">
            Zelfde werkgever en inhoud (titel, omschrijving, salaris), maar een andere URL.
          </p>
        </div>
        {queues.duplicateGroups.length === 0 ? (
          <p className="text-sm text-(--text-muted)">Geen mogelijke duplicaten gevonden.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {queues.duplicateGroups.map((group) => (
              <div
                key={group[0].id}
                className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
              >
                <p className="text-sm font-medium text-(--text-primary)">
                  {group[0].companies?.name} &middot; {group[0].original_title}
                </p>
                <ul className="mt-2 flex flex-col gap-1">
                  {group.map((v) => (
                    <li key={v.id}>
                      <a
                        href={v.vacancy_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-(--brand-primary) hover:underline"
                      >
                        {v.vacancy_url}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="flex flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold text-(--text-primary)">
            Arbeidsvoorwaarden controleren ({benefitReviewItems.length})
          </h2>
          <p className="text-sm text-(--text-muted)">
            Lage confidence, conflicterende herkenning (zowel een positieve als een ontkennende
            match), AI-detecties die nog niet zijn bevestigd, of vacatures met vacaturetekst maar
            zonder enige herkende arbeidsvoorwaarde.
          </p>
        </div>
        {benefitReviewItems.length === 0 ? (
          <p className="text-sm text-(--text-muted)">Niets om te controleren.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {benefitReviewItems.map(({ vacancy, flags, missingCategorization }) => (
              <div
                key={vacancy.id}
                className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <a
                    href={vacancy.vacancy_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-medium text-(--text-primary) hover:underline"
                  >
                    {vacancy.original_title}
                  </a>
                  <span className="text-sm text-(--text-muted)">{vacancy.companies?.name}</span>
                </div>
                {missingCategorization && (
                  <p className="mt-2 text-sm text-(--status-warning)">
                    Deze vacature heeft vacaturetekst, maar geen enkele arbeidsvoorwaarde is
                    herkend - mogelijk heeft de detectie iets gemist.
                  </p>
                )}
                {flags.length > 0 && (
                  <div className="mt-3 flex flex-col gap-2">
                    {flags.map((flag) => (
                      <BenefitCorrectionForm
                        key={flag.key}
                        vacancyId={vacancy.id}
                        originalTitle={vacancy.original_title}
                        flag={flag}
                      />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
