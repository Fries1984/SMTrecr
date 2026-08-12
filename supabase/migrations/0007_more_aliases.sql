-- More real-world alias gaps found while working the /controle queue down
-- (multiple new competitors added since 0006: Van Werven, Van der Spek,
-- Anema, Wacker Neuson, Toyota, Staad, JCB, Kemp groep).

do $$
declare
  fam_allround uuid := (select id from public.job_families where name = 'Allround monteur');
  fam_voorman uuid := (select id from public.job_families where name = 'Voorman techniek');
  fam_specialist uuid := (select id from public.job_families where name = 'Technisch specialist');
  fam_opbouw uuid := (select id from public.job_families where name = 'Opbouwmonteur');
  fam_verhuur uuid := (select id from public.job_families where name = 'Verhuurmedewerker');
  fam_verkoper uuid := (select id from public.job_families where name = 'Verkoper machines');
begin
  insert into public.title_aliases (job_family_id, alias, alias_normalized) values
    -- A bare "Monteur <iets>" with no werkplaats/buitendienst/opleiding
    -- qualifier (e.g. "Monteur Grondverzetmachines") is, by definition of
    -- lacking any of those qualifiers, a general/allround monteur role.
    -- Safe as a low-specificity fallback: normalization always prefers the
    -- longest matching alias, so "werkplaatsmonteur" etc. still win first.
    (fam_allround, 'monteur', 'monteur'),

    (fam_voorman, 'chef werkplaats', 'chef werkplaats'),
    (fam_voorman, 'werkplaatschef', 'werkplaatschef'),

    (fam_specialist, 'garantiespecialist', 'garantiespecialist'),

    (fam_opbouw, 'montagemonteur', 'montagemonteur'),

    (fam_verhuur, 'rental manager', 'rental manager'),

    (fam_verkoper, 'sales manager', 'sales manager')
  on conflict (alias_normalized) do nothing;
end $$;
