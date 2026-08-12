# SMT Recruitment Intelligence Platform

Verzamelt vacatures van SMT Netherlands en concurrenten, standaardiseert functietitels,
classificeert senioriteit (starter / medior / senior / onbekend) en parseert gepubliceerde
salarissen. Resultaten zijn te bekijken en te corrigeren in een intern dashboard.

## Projectstructuur

```
SMT/
├── dashboard/     Next.js (App Router, TypeScript, Tailwind, Supabase, Recharts, Zod)
├── scraper/       Python 3.12+ scrapers en classificatiepijplijn
└── supabase/
    ├── migrations/   Database schema + Row Level Security
    └── seed/         Referentiedata (functiegroepen, aliassen) + voorbeelddata
```

## Architectuur in het kort

1. **Scraper** (`scraper/`) haalt vacatures op van een site (nu: Zeppelin CAT), normaliseert
   de titel naar een functiegroep, classificeert senioriteit, parseert het salaris, en
   schrijft het resultaat naar Supabase via de service-role key (bypassest RLS, alleen
   server-side).
2. **Database** (`supabase/`) bewaart alles: bedrijven, functiegroepen, titelaliassen,
   vacatures, scrape-runs en handmatige correctieregels. Row Level Security zorgt dat alleen
   ingelogde SMT-gebruikers via de dashboard-app kunnen lezen/corrigeren.
3. **Dashboard** (`dashboard/`) toont KPI's, filters, grafieken en een controle-pagina waar
   classificaties handmatig gecorrigeerd kunnen worden. Correcties kunnen als herbruikbare
   regel worden opgeslagen (`manual_classification_rules`), die de scraper bij elke volgende
   run automatisch opnieuw toepast.

## 1. Database opzetten (Supabase)

1. Maak een Supabase-project aan (of gebruik een bestaand project).
2. Voer de migrations in volgorde uit tegen je Supabase Postgres-database, bijvoorbeeld met
   de Supabase CLI:
   ```bash
   supabase link --project-ref <jouw-project-ref>
   supabase db push
   ```
   Of voer de bestanden in `supabase/migrations/` handmatig uit (in oplopende volgorde) via de
   SQL-editor in het Supabase dashboard, of met `psql`:
   ```bash
   psql "$DATABASE_URL" -f supabase/migrations/0001_init.sql
   psql "$DATABASE_URL" -f supabase/migrations/0002_rls.sql
   psql "$DATABASE_URL" -f supabase/migrations/0003_seed_reference_data.sql
   ```
3. (Optioneel) laad voorbeelddata voor een lege lokale omgeving:
   ```bash
   psql "$DATABASE_URL" -f supabase/seed/sample_vacancies.sql
   ```
4. Maak in **Authentication → Users** een account aan voor elke SMT-medewerker die toegang
   moet krijgen. Zet **publieke sign-up uit** (Authentication → Settings) - accounts worden
   alleen door een beheerder aangemaakt of uitgenodigd. Dit is de belangrijkste
   toegangscontrole: alleen wie een account krijgt, kan inloggen.
5. Noteer de project-URL en sleutels (Project Settings → API Keys):
   - **Publishable / anon key** → voor `dashboard/.env.local` (veilig voor de browser, alle
     toegang loopt via Row Level Security).
   - **Secret / service_role key** → voor `scraper/.env` (**nooit** in de frontend, omzeilt
     RLS volledig).

## 2. Scraper opzetten

```bash
cd scraper
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
playwright install chromium   # alleen nodig voor toekomstige JS-vacaturesites

cp .env.example .env
# vul SUPABASE_URL en SUPABASE_SERVICE_ROLE_KEY in .env in
```

Zeppelin-scraper draaien:

```bash
python -m scraper.run zeppelin_cat
# of alle geregistreerde scrapers:
python -m scraper.run --all
```

Elke run:
- doorloopt alle paginering van de vacatureoverzichtspagina en verzamelt unieke links;
- haalt elke detailpagina op met maximaal 1 request/seconde;
- normaliseert de titel, classificeert senioriteit en parseert het salaris;
- past actieve handmatige correctieregels toe;
- schrijft/update vacatures (uniek op `company_id` + `vacancy_url`);
- sluit een vacature pas na twee opeenvolgende succesvolle runs waarin hij niet meer
  voorkomt;
- logt fouten per pagina zonder de hele run te stoppen, en registreert de run in
  `scrape_runs`.

### Tests

```bash
cd scraper
pytest
```

52 tests, inclusief tests tegen echte (opgeslagen) HTML van de Zeppelin-site, dekken
functienormalisatie, senioriteitclassificatie, de salarisparser en deduplicatie.

### Voorbeelddata zonder database

```bash
python sample_data/run_pipeline_demo.py
```

Laat zien hoe een paar voorbeeldvacatures (`sample_data/sample_vacancies.json`) door de
classificatiepijplijn worden verwerkt, zonder dat er een databaseverbinding nodig is.

## 3. Dashboard opzetten

```bash
cd dashboard
npm install
cp .env.example .env.local
# vul NEXT_PUBLIC_SUPABASE_URL en NEXT_PUBLIC_SUPABASE_ANON_KEY in .env.local in

npm run dev
```

Open [http://localhost:3000](http://localhost:3000) - je wordt doorgestuurd naar `/login`.
Log in met een account dat je in Supabase Authentication hebt aangemaakt (zie stap 4 hierboven).

Beschikbare pagina's na inloggen:

| Route | Inhoud |
|---|---|
| `/dashboard` | KPI's, vacatures per concurrent, salarisspreiding per functiegroep |
| `/vacatures` | Volledige lijst met filters (werkgever, functiegroep, senioriteit, locatie, provincie, salaris, status) |
| `/functies` | Functiegroepen met herkende titelaliassen en actieve aantallen |
| `/concurrenten` | Gevolgde bedrijven met status van de laatste scrape-run |
| `/controle` | Vacatures die aandacht nodig hebben (geen functiegroep, lage confidence, onduidelijk salaris, ontbrekende locatie, mogelijke duplicaten) met correctieformulier |
| `/instellingen/bedrijven` | Bedrijven toevoegen/activeren voor de scraper |

Productie-build testen:

```bash
npm run build
npm run start
```

## Beveiliging

- Environment variables voor alle geheimen; `.env*` staat in `.gitignore`.
- De Supabase **service role / secret key** wordt uitsluitend gebruikt in `scraper/.env`
  (server-side proces) en komt nooit in de dashboard-code of `NEXT_PUBLIC_*`-variabelen.
- **Row Level Security** staat aan op alle tabellen; lezen/schrijven vanuit de browser kan
  alleen als ingelogde gebruiker.
- Alleen ingelogde SMT-gebruikers zien het dashboard: `src/proxy.ts` (Next.js 16's opvolger
  van `middleware.ts`) verfrist de sessie en stuurt niet-ingelogde bezoekers naar `/login`;
  elke pagina onder `(app)/` controleert de sessie nogmaals server-side
  (`src/lib/auth.ts#requireUser`). Toegang wordt beperkt door publieke sign-up uit te zetten
  in Supabase en accounts alleen handmatig aan te maken.
- De scraper scrapet beleefd (max. 1 request/seconde) en logt fouten per pagina zonder de
  hele run te laten crashen.

## .env bestanden

| Bestand | Gebruikt door | Bevat |
|---|---|---|
| `scraper/.env` (van `.env.example`) | Python-scraper | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (geheim) |
| `dashboard/.env.local` (van `.env.example`) | Next.js dashboard | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` (publiek, RLS-beperkt) |

## Volgorde voor lokale ontwikkeling

1. Database migrations + seed uitvoeren (stap 1).
2. Scraper draaien tegen Zeppelin om echte data te krijgen, of het voorbeelddata-seedbestand
   laden voor snelle UI-tests zonder scrapen.
3. Dashboard starten en inloggen.
4. Nieuwe correcties op `/controle` maken en opslaan als regel; de volgende scraper-run past
   ze automatisch opnieuw toe.
