"""Small tests of the pieces that do not use a model."""

import asyncio

from scout.fetch import Page, html_to_page, site_key
from scout.registry import get_by_siren, search_registry
from scout.signals import find_siren_candidates, luhn_ok
from scout.verify import evidence_on_page, verify

from .conftest import GOOD_SIREN, PAGES, SITE, WRONG_SIREN


def test_luhn():
    assert luhn_ok(GOOD_SIREN)
    assert not luhn_ok("912345676")


def test_siren_found_in_legal_notice_with_spaces():
    page = Page(url=SITE + "/mentions-legales", title="", description="",
                text="Quantix SAS, RCS Grenoble 912 345 675. TVA FR 12 853000008")
    sirens = [c["siren"] for c in find_siren_candidates([page])]
    assert sirens == [GOOD_SIREN, WRONG_SIREN]


def test_random_numbers_are_not_sirens():
    page = Page(url=SITE, title="", description="", text="Call us: SIRET 123 456 789 00012, phone 0612345678")
    assert find_siren_candidates([page]) == []  # 123456789 fails the Luhn check


def test_html_to_page():
    page = html_to_page(SITE + "/", PAGES["/"])
    assert page.title.startswith("Quantix")
    assert "tracking" not in page.text  # scripts removed
    assert page.text.startswith("Quantix builds photonic")  # meta description first
    assert any(link.url.endswith("/mentions-legales") for link in page.links)
    assert any("github.com/quantix-labs" in link.url for link in page.external_links)
    assert not any("twitter" in link.url for link in page.links)
    assert site_key("https://www.quantix.fr/a") == site_key("http://quantix.fr") == "quantix.fr"


def test_robots_txt_respected(fetcher):
    assert fetcher.get_page(SITE + "/login") is None
    assert fetcher.get_page(SITE + "/a-propos") is not None


def test_registry_parsing(fetcher):
    record = get_by_siren(fetcher, GOOD_SIREN)
    assert record.name == "QUANTIX" and record.city == "GRENOBLE" and record.legal_form == "SAS"
    assert record.headcount == "20-49"
    assert [o.name for o in record.officers] == ["Claire Martin", "Paul Dubois"]
    assert record.finances[0] == {"year": "2024", "revenue": 1200000, "net_income": -3000000}
    assert len(search_registry(fetcher, "quantix")) == 2
    assert get_by_siren(fetcher, "12") is None


def test_evidence_matching_tolerates_small_differences():
    text = "Quantix a été fondée en 2021 par Claire Martin et Paul Dubois, deux docteurs."
    assert evidence_on_page("Quantix a été fondée en 2021 par Claire Martin", text)
    assert evidence_on_page("Quantix a ete fondée en 2021 par Claire Martin", text)  # one missing accent
    assert not evidence_on_page("Quantix was founded in 2019 by John Smith", text)


def test_verifier_removes_invented_claims(fetcher):
    page = fetcher.get_page(SITE + "/a-propos")
    profile = {
        "founding_year": {"value": "2021", "source_url": page.url,
                          "evidence": "Quantix a été fondée en 2021 par Claire Martin et Paul Dubois"},
        "last_funding": {"value": "Series B, 50M€", "source_url": page.url,
                         "evidence": "Quantix raised 50 million euros in Series B"},
        "founders": [],
    }
    record = get_by_siren(fetcher, GOOD_SIREN)
    out = verify(profile, [page], record, {"siren": GOOD_SIREN, "confidence": "high"})
    assert out["profile"]["founding_year"]["value"] == "2021"
    assert out["profile"]["last_funding"] is None  # invented: removed
    assert out["grounding"] == {"claims": 2, "grounded": 1, "rate": 0.5}
    assert any("removed" in c["message"] for c in out["checks"])


def test_verifier_flags_closed_company(fetcher):
    record = get_by_siren(fetcher, WRONG_SIREN)
    out = verify({}, [], record, {"siren": WRONG_SIREN, "confidence": "low"})
    levels = [c["level"] for c in out["checks"]]
    assert levels.count("alert") == 2  # no pages read + company closed


def test_mcp_server_exposes_tools():
    from scout.mcp_server import server

    tools = asyncio.run(server.list_tools())
    assert {t.name for t in tools} == {"research_startup", "search_french_registry"}
