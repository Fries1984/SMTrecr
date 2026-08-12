from unittest.mock import MagicMock, patch

from bs4 import BeautifulSoup

from scraper.sites.generic import GenericScraper

BASE_URL = "https://example-employer.nl/vacatures"


def make_scraper() -> GenericScraper:
    return GenericScraper(company_slug="example-employer", base_url=BASE_URL)


def make_response(html: str) -> MagicMock:
    response = MagicMock()
    response.text = html
    return response


def test_extract_job_like_links_prefers_child_paths():
    html = f"""
    <html><body>
      <a href="{BASE_URL}/servicemonteur-almere">Servicemonteur Almere</a>
      <a href="{BASE_URL}/hoofdmonteur-duiven">Hoofdmonteur Duiven</a>
      <a href="/contact">Contact</a>
      <a href="/privacy-statement">Privacy</a>
      <a href="https://external-site.com/vacatures/foo">External</a>
      <a href="{BASE_URL}">Terug naar overzicht</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = make_scraper()
    links = scraper._extract_job_like_links(soup, BASE_URL)

    assert f"{BASE_URL}/servicemonteur-almere" in links
    assert f"{BASE_URL}/hoofdmonteur-duiven" in links
    assert not any("contact" in link for link in links)
    assert not any("privacy" in link for link in links)
    assert not any("external-site.com" in link for link in links)
    assert BASE_URL not in [link.rstrip("/") for link in links]


def test_extract_job_like_links_ignores_www_vs_bare_domain_mismatch():
    # Real-world case (werkenbijsmt.nl): base_url stored with "www.", but
    # the site redirects to (and links from) the bare domain. Must not be
    # treated as "external" just because of that.
    base_url = "https://www.werkenbijsmt.nl/vacatures/"
    html = """
    <html><body>
      <a href="https://werkenbijsmt.nl/vacature/servicemonteur-werkplaats/">Servicemonteur</a>
      <a href="https://werkenbijsmt.nl/vacature/leerling-monteur-bbl/">Leerling monteur</a>
      <a href="https://werkenbijsmt.nl/vacatures/">Terug naar overzicht</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = GenericScraper(company_slug="smt-netherlands", base_url=base_url)
    links = scraper._extract_job_like_links(soup, base_url)

    assert "https://werkenbijsmt.nl/vacature/servicemonteur-werkplaats/" in links
    assert "https://werkenbijsmt.nl/vacature/leerling-monteur-bbl/" in links
    assert len(links) == 2


def test_extract_job_like_links_root_listing_page_does_not_match_everything():
    # Real-world case (werkenbijwackerneuson.nl): the "listing page" is the
    # site root itself (a single-page WordPress site with vacancies embedded
    # via an anchor link). With base_segments empty, the child-path check
    # must not trivially match every link on the domain.
    base_url = "https://werkenbijwackerneuson.nl/"
    html = """
    <html><body>
      <a href="https://werkenbijwackerneuson.nl/vacatures/monteur-binnendienst-deventer/">Monteur</a>
      <a href="https://werkenbijwackerneuson.nl/over-ons/">Over ons</a>
      <a href="https://werkenbijwackerneuson.nl/team/">Team</a>
      <a href="#vacatures">Naar vacatures</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = GenericScraper(company_slug="wacker-neuson", base_url=base_url)
    links = scraper._extract_job_like_links(soup, base_url)

    assert links == ["https://werkenbijwackerneuson.nl/vacatures/monteur-binnendienst-deventer/"]


def test_extract_job_like_links_matches_vacancy_css_class_without_keyword_in_text():
    # Real-world case (vanwerven.nl/werken-bij): vacancy cards are top-level
    # paths with no job keyword in the URL or visible link text at all - the
    # only signal is the anchor's own CSS class, e.g. class="block
    # block--vacature". The vacancy title itself lives in an inner <h3>.
    html = f"""
    <html><body>
      <a href="https://example-employer.nl/monteur-grondverzetmachines"
         class="col-sm-6 block block--vacature">
        <h3>Monteur Grondverzetmachines</h3>
      </a>
      <a href="https://example-employer.nl/over-ons" class="col-sm-6 block block--pagina">
        <h3>Over ons</h3>
      </a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = make_scraper()
    links = scraper._extract_job_like_links(soup, BASE_URL)

    assert links == ["https://example-employer.nl/monteur-grondverzetmachines"]


def test_extract_job_like_links_excludes_about_us_subpages_of_the_listing():
    # Real-world case (vanwerven.nl/werken-bij/ons-werk): a company-culture
    # page that is technically a "child" of the listing path but not a
    # vacancy - must not be picked up just because of that path relationship.
    html = f"""
    <html><body>
      <a href="{BASE_URL}/monteur-almere">Monteur Almere</a>
      <a href="{BASE_URL}/ons-werk">#onswerk</a>
      <a href="{BASE_URL}/onze-mentaliteit">Onze mentaliteit</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = make_scraper()
    links = scraper._extract_job_like_links(soup, BASE_URL)

    assert links == [f"{BASE_URL}/monteur-almere"]


def test_extract_job_like_links_excludes_skip_link_and_listing_nav_links():
    # Real-world case (careers.boels.com): an accessibility "skip to
    # content" link whose href is the listing page's own URL with the
    # query string percent-encoded straight into the path
    # ("/vacatures%3FworkArea%3DTechniek#main-content", so it isn't caught
    # by the plain self-link comparison), plus plain "back to the overview"
    # nav links pointing at the bare listing path - neither is a vacancy.
    html = f"""
    <html><body>
      <a href="{BASE_URL}%3FworkArea%3DTechniek#main-content">Skip naar content</a>
      <a href="https://example-employer.nl/vacatures">Alle vacatures</a>
      <a href="https://example-employer.nl/vacatures">Onze vacatures</a>
      <a href="{BASE_URL}/monteur-almere">Monteur Almere</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = make_scraper()
    links = scraper._extract_job_like_links(soup, BASE_URL)

    assert links == [f"{BASE_URL}/monteur-almere"]


def test_parse_detail_rejects_hashtag_campaign_title():
    html = "<html><body><main><h1>#onswerk</h1><p>Trots op mooie projecten.</p></main></body></html>"
    scraper = make_scraper()
    assert scraper.parse_detail(f"{BASE_URL}/ons-werk", html) is None


def test_extract_job_like_links_keyword_fallback_for_different_path():
    html = """
    <html><body>
      <a href="/careers/12345">Open Position</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    scraper = make_scraper()
    links = scraper._extract_job_like_links(soup, BASE_URL)
    assert any("careers/12345" in link for link in links)


def test_find_next_page_via_rel_next():
    html = f'<html><body><a rel="next" href="{BASE_URL}?page=2">Volgende</a></body></html>'
    soup = BeautifulSoup(html, "lxml")
    next_url = GenericScraper._find_next_page(soup, BASE_URL)
    assert next_url == f"{BASE_URL}?page=2"


def test_find_next_page_via_text():
    html = f'<html><body><a href="{BASE_URL}?p=2">Volgende</a></body></html>'
    soup = BeautifulSoup(html, "lxml")
    next_url = GenericScraper._find_next_page(soup, BASE_URL)
    assert next_url == f"{BASE_URL}?p=2"


def test_find_next_page_returns_none_on_last_page():
    html = "<html><body><p>Geen paginering hier.</p></body></html>"
    soup = BeautifulSoup(html, "lxml")
    assert GenericScraper._find_next_page(soup, BASE_URL) is None


def test_parse_detail_uses_jobposting_jsonld():
    html = """
    <html><body>
      <script type="application/ld+json">
      {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": "Servicemonteur Buitendienst",
        "description": "<p>Je lost storingen op bij de klant en stelt zelfstandig diagnoses.</p>",
        "datePosted": "2026-01-15",
        "jobLocation": {
          "@type": "Place",
          "address": {"@type": "PostalAddress", "addressLocality": "Almere"}
        },
        "baseSalary": {
          "@type": "MonetaryAmount",
          "currency": "EUR",
          "value": {
            "@type": "QuantitativeValue",
            "minValue": 3200,
            "maxValue": 3900,
            "unitText": "MONTH"
          }
        }
      }
      </script>
      <h1>Fallback titel (moet genegeerd worden)</h1>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/servicemonteur-buitendienst", html)

    assert vacancy is not None
    assert vacancy.original_title == "Servicemonteur Buitendienst"
    assert vacancy.location == "Almere"
    assert vacancy.province == "Flevoland"
    assert "storingen" in vacancy.description
    assert vacancy.salary_text == "€3200 - €3900 per maand"
    assert vacancy.published_at is not None
    assert vacancy.raw_data["source"] == "jsonld"


def test_parse_detail_scans_page_for_salary_when_jsonld_has_none():
    # Real-world case (careers.boels.com): the JobPosting JSON-LD has no
    # baseSalary at all, and its own "description" field is itself only a
    # partial excerpt of the page (missing the "Wat wij bieden" benefits
    # section where the salary actually lives) - a missing baseSalary must
    # not be read as "this vacancy has no published salary" without first
    # checking the rendered page the same way the no-JSON-LD path already
    # does.
    html = """
    <html><body>
      <script type="application/ld+json">
      {
        "@type": "JobPosting",
        "title": "Monteur Binnendienst Groot Materieel",
        "description": "<p>Je repareert en onderhoudt groot materieel.</p>"
      }
      </script>
      <main>
        <ul>
          <li>Werken aan een breed en veelzijdig machinepark;</li>
          <li>Een salaris tussen de € 2.665 en 3.635,- op basis van 40 uur per week;</li>
        </ul>
      </main>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/monteur-binnendienst-groot-materieel", html)

    assert vacancy is not None
    assert vacancy.salary_text is not None
    assert "2.665" in vacancy.salary_text
    assert vacancy.raw_data["source"] == "jsonld"


def test_parse_detail_ignores_non_eur_salary():
    html = """
    <html><body>
      <script type="application/ld+json">
      {
        "@type": "JobPosting",
        "title": "Mechanic",
        "baseSalary": {
          "@type": "MonetaryAmount",
          "currency": "USD",
          "value": {"@type": "QuantitativeValue", "minValue": 3000, "maxValue": 4000, "unitText": "MONTH"}
        }
      }
      </script>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/mechanic", html)
    assert vacancy is not None
    assert vacancy.salary_text is None


def test_parse_detail_falls_back_to_heuristics_without_jsonld():
    html = """
    <html><body>
      <main>
        <h1>Werkplaatsmonteur Zwolle</h1>
        <p>Je voert onderhoud uit in onze werkplaats in Zwolle.</p>
        <ul><li>Salaris tussen €3.000 en €3.600 per maand.</li></ul>
      </main>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/werkplaatsmonteur-zwolle", html)

    assert vacancy is not None
    assert vacancy.original_title == "Werkplaatsmonteur Zwolle"
    assert vacancy.location == "Zwolle"
    assert vacancy.province == "Overijssel"
    assert "€3.000" in vacancy.salary_text
    assert vacancy.raw_data["source"] == "heuristic"


def test_parse_detail_rejects_listing_page_mistaken_for_a_vacancy():
    # Real-world case (pols.nl/en/job-vacancies/): an English-language
    # overview page whose own <h1> just says "Vacancies" got treated as a
    # detail page by the link heuristics. Must not become a phantom vacancy.
    html = "<html><body><main><h1>Vacancies</h1><p>Browse our open roles below.</p></main></body></html>"
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/../en/job-vacancies/", html)
    assert vacancy is None


def test_parse_detail_returns_none_without_title():
    html = "<html><body><main>Geen titel hier.</main></body></html>"
    scraper = make_scraper()
    assert scraper.parse_detail(f"{BASE_URL}/broken", html) is None


def test_parse_detail_reads_location_from_map_marker_icon():
    # Real-world pattern (werkenbijsmt.nl, Elementor page builder): the town
    # ("Emmeloord") isn't in CITY_TO_PROVINCE, but sits right next to a
    # Font Awesome map-marker icon - a near-universal location convention.
    html = """
    <html><body>
      <main>
        <h1>Servicemonteur Werkplaats</h1>
        <div class="elementor-icon-box-wrapper">
          <div class="elementor-icon-box-icon">
            <span class="elementor-icon">
              <svg class="e-font-icon-svg e-fas-map-marker-alt"></svg>
            </span>
          </div>
          <div class="elementor-icon-box-content">
            <p class="elementor-icon-box-title"><span>Emmeloord</span></p>
          </div>
        </div>
        <p>Je voert onderhoud uit aan grote machines.</p>
      </main>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/servicemonteur-werkplaats", html)
    assert vacancy is not None
    assert vacancy.location == "Emmeloord"


def test_never_invents_location_when_no_known_city_mentioned():
    html = """
    <html><body>
      <main>
        <h1>Remote Developer</h1>
        <p>Je werkt volledig op afstand, ergens in Europa.</p>
      </main>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/remote-developer", html)
    assert vacancy is not None
    assert vacancy.location is None
    assert vacancy.province is None


def test_parse_detail_rejects_landing_page_title():
    # Real-world case (toyota-forklifts.nl/werken-bij-toyota/): a "Kom
    # werken bij <Company>" intro page matched the "werken-bij" job keyword
    # via its own URL, but its title is a landing page, not a posting.
    html = "<html><body><main><h1>Kom werken bij Toyota Material Handling</h1></main></body></html>"
    scraper = make_scraper()
    assert scraper.parse_detail(f"{BASE_URL}/werken-bij-toyota", html) is None


def test_collect_links_falls_back_to_rendered_html_when_static_finds_almost_nothing():
    # Real-world case (toyota-forklifts.nl): the vacancy list is populated
    # by a client-side widget calling a JSON API, so a plain GET only turns
    # up an unrelated landing-page link. Must retry through fetch_rendered.
    static_html = f'<html><body><a href="{BASE_URL}/../werken-bij-toyota/">Kom werken bij ons</a></body></html>'
    rendered_html = f"""
    <html><body>
      <a href="{BASE_URL}/servicemonteur-zuid-holland">Servicemonteur Zuid-Holland</a>
      <a href="{BASE_URL}/servicemonteur-noord-holland">Servicemonteur Noord-Holland</a>
      <a href="{BASE_URL}/magazijnmedewerker">Magazijnmedewerker</a>
    </body></html>
    """
    scraper = make_scraper()
    with patch.object(scraper, "fetch", return_value=make_response(static_html)) as mock_fetch, patch.object(
        scraper, "fetch_rendered", return_value=rendered_html
    ) as mock_rendered, patch.object(scraper, "_find_next_page", return_value=None):
        links = scraper.collect_links()

    mock_fetch.assert_called_once()
    mock_rendered.assert_called_once_with(BASE_URL)
    assert f"{BASE_URL}/servicemonteur-zuid-holland" in links
    assert f"{BASE_URL}/servicemonteur-noord-holland" in links
    assert f"{BASE_URL}/magazijnmedewerker" in links


def test_collect_links_skips_rendered_fallback_when_static_finds_enough():
    static_html = f"""
    <html><body>
      <a href="{BASE_URL}/monteur-a">Monteur A</a>
      <a href="{BASE_URL}/monteur-b">Monteur B</a>
      <a href="{BASE_URL}/monteur-c">Monteur C</a>
    </body></html>
    """
    scraper = make_scraper()
    with patch.object(scraper, "fetch", return_value=make_response(static_html)), patch.object(
        scraper, "fetch_rendered"
    ) as mock_rendered, patch.object(scraper, "_find_next_page", return_value=None):
        links = scraper.collect_links()

    mock_rendered.assert_not_called()
    assert len(links) == 3


def test_parse_detail_reads_hays_field_list_widget():
    # Real-world case (webmicrosites.hays.nl, Hitachi's microsite): the
    # widget has no JobPosting JSON-LD and its first <h1> on the page is the
    # site's own masthead ("Hitachi Construction Machinery"), not the job -
    # the real title only lives in this fixed-class field list.
    html = """
    <html><body>
      <h1>Hitachi Construction Machinery</h1>
      <form class="form_buttons">
        <p class="detailedTitle">Internship Digital Marketing</p>
        <p class="detailedLocation"><span>Location:</span>Amsterdam, Noord-Holland</p>
        <p class="detailedSalary"><span>Salary/Rate:</span></p>
        <p class="detailedRef"><span>Job Reference:</span>1058339</p>
        <div class="detailedDescription"><p>Join our marketing team for five months.</p></div>
      </form>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/-/job-details/1058339", html)

    assert vacancy is not None
    assert vacancy.original_title == "Internship Digital Marketing"
    assert vacancy.location == "Amsterdam"
    assert vacancy.province == "Noord-Holland"
    assert vacancy.external_id == "1058339"
    # Field present but empty in the markup - never fabricate a value.
    assert vacancy.salary_text is None


def test_parse_detail_field_list_scans_description_when_salary_field_is_empty():
    # Real-world case (Hitachi via webmicrosites.hays.nl): the dedicated
    # "Salary/Rate:" field is empty, but the salary is stated as a
    # "jaarsalaris" range inside the free-text description instead - must
    # fall back to scanning it rather than reporting no salary at all.
    html = """
    <html><body>
      <form class="form_buttons">
        <p class="detailedTitle">Field Service Engineer</p>
        <p class="detailedSalary"><span>Salary/Rate:</span></p>
        <div class="detailedDescription">
          <p>Een bruto jaarsalaris tussen €45.000 en €61.500 (inclusief vakantiegeld).</p>
        </div>
      </form>
    </body></html>
    """
    scraper = make_scraper()
    vacancy = scraper.parse_detail(f"{BASE_URL}/-/job-details/1", html)

    assert vacancy is not None
    assert vacancy.salary_text is not None
    assert "45.000" in vacancy.salary_text


def test_parse_detail_falls_back_to_rendered_html_when_static_is_thin():
    # Real-world case (Hitachi via webmicrosites.hays.nl): a plain GET on a
    # detail page returns only the site's static shell (no JobPosting
    # JSON-LD, no field-list widget, "Job opportunities" as the only body
    # text) because the job content is populated client-side. Every
    # statically-fetched page therefore looked identical and near-empty -
    # must retry through fetch_rendered and use that result instead.
    thin_html = "<html><body><h1>Hitachi Construction Machinery</h1><main>Job opportunities</main></body></html>"
    rendered_html = """
    <html><body>
      <form class="form_buttons">
        <p class="detailedTitle">Internship Digital Marketing</p>
        <p class="detailedLocation"><span>Location:</span>Amsterdam, Noord-Holland</p>
        <p class="detailedSalary"><span>Salary/Rate:</span></p>
        <div class="detailedDescription"><p>""" + ("Real job content. " * 20) + """</p></div>
      </form>
    </body></html>
    """
    scraper = make_scraper()
    with patch.object(scraper, "fetch_rendered", return_value=rendered_html) as mock_rendered:
        vacancy = scraper.parse_detail(f"{BASE_URL}/-/job-details/1058339", thin_html)

    mock_rendered.assert_called_once_with(f"{BASE_URL}/-/job-details/1058339")
    assert vacancy is not None
    assert vacancy.original_title == "Internship Digital Marketing"
    assert len(vacancy.description) > 80


def test_parse_detail_skips_rendered_fallback_when_static_has_enough_content():
    html = f"""
    <html><body>
      <main>
        <h1>Servicemonteur Almere</h1>
        <p>{"Uitgebreide functieomschrijving. " * 10}</p>
      </main>
    </body></html>
    """
    scraper = make_scraper()
    with patch.object(scraper, "fetch_rendered") as mock_rendered:
        vacancy = scraper.parse_detail(f"{BASE_URL}/servicemonteur-almere", html)

    mock_rendered.assert_not_called()
    assert vacancy is not None
    assert vacancy.original_title == "Servicemonteur Almere"


def test_parse_detail_filters_out_titles_not_matching_search_term_in_url():
    # Real-world case (duravermeer.nl/werken-bij/vacatures?search=monteur):
    # the site's own "search=" filter is client-side only and never
    # actually narrows the server-rendered (or even JS-rendered) result
    # list - a plain scrape of that URL returned the company's entire job
    # board (360 postings across every department) instead of the ~10
    # monteur-related ones the URL asked for. The scraper must apply that
    # filter itself.
    scraper = GenericScraper(
        company_slug="dura", base_url="https://example-employer.nl/vacatures?search=monteur"
    )
    matching_html = "<html><body><main><h1>Allround Monteur</h1><p>Techniek.</p></main></body></html>"
    non_matching_html = "<html><body><main><h1>Betontimmerman</h1><p>Bouw.</p></main></body></html>"

    matching = scraper.parse_detail("https://example-employer.nl/vacatures/monteur-1", matching_html)
    non_matching = scraper.parse_detail(
        "https://example-employer.nl/vacatures/timmerman-1", non_matching_html
    )

    assert matching is not None
    assert matching.original_title == "Allround Monteur"
    assert non_matching is None


def test_parse_detail_applies_no_search_filter_when_url_has_none():
    scraper = GenericScraper(company_slug="dura", base_url="https://example-employer.nl/vacatures")
    html = "<html><body><main><h1>Betontimmerman</h1><p>Bouw.</p></main></body></html>"
    vacancy = scraper.parse_detail("https://example-employer.nl/vacatures/timmerman-1", html)
    assert vacancy is not None
