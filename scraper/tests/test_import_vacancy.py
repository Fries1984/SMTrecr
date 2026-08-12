from bs4 import BeautifulSoup

from scraper.import_vacancy import _extract_company_name, _slugify


def test_extract_company_name_from_jsonld_hiring_organization():
    html = """
    <html><body>
      <script type="application/ld+json">
      {"@type": "JobPosting", "title": "Monteur", "hiringOrganization": {"@type": "Organization", "name": "Acme B.V."}}
      </script>
    </body></html>
    """
    soup = BeautifulSoup(html, "lxml")
    assert _extract_company_name(soup) == "Acme B.V."


def test_extract_company_name_falls_back_to_og_site_name():
    html = '<html><head><meta property="og:site_name" content="Acme Werkt"></head><body></body></html>'
    soup = BeautifulSoup(html, "lxml")
    assert _extract_company_name(soup) == "Acme Werkt"


def test_extract_company_name_returns_none_when_not_stated():
    html = "<html><body><h1>Monteur</h1></body></html>"
    soup = BeautifulSoup(html, "lxml")
    assert _extract_company_name(soup) is None


def test_slugify_normalizes_accents_and_punctuation():
    assert _slugify("Acme B.V.") == "acme-b-v"
    assert _slugify("Zeppelin Cät!") == "zeppelin-cat"


def test_slugify_never_returns_empty():
    assert _slugify("###") == "onbekend-bedrijf"
