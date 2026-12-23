"""A fake startup website and a fake registry, so tests run offline and always give the same answers."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from scout.fetch import Fetcher

SITE = "https://www.quantix.fr"
GOOD_SIREN = "912345675"
WRONG_SIREN = "853000008"


def page(title: str, body: str, links: list[tuple[str, str]] = ()) -> str:
    nav = "".join(f'<a href="{href}">{text}</a>' for href, text in links)
    return (f"<html><head><title>{title}</title>"
            f'<meta name="description" content="Quantix builds photonic quantum processors for industry.">'
            f"</head><body><nav>{nav}</nav><main>{body}</main>"
            f"<script>var tracking = 1;</script></body></html>")


NAV = [("/a-propos", "À propos"), ("/equipe", "Équipe"), ("/presse", "Presse"),
       ("/carrieres", "Carrières"), ("/mentions-legales", "Mentions légales"), ("/login", "Connexion"),
       ("https://github.com/quantix-labs", "GitHub"), ("https://twitter.com/quantix", "Twitter")]

PAGES = {
    "/": page("Quantix - photonic quantum computing", "<h1>Quantum computing with light</h1>"
              "<p>Quantix designs photonic quantum processors for pharmaceutical and energy companies.</p>", NAV),
    "/a-propos": page("À propos - Quantix", "<p>Quantix a été fondée en 2021 par Claire Martin et Paul Dubois, "
                      "deux docteurs issus du laboratoire CNRS de Grenoble.</p>"
                      "<p>Notre siège est à Grenoble.</p>", NAV),
    "/equipe": page("Équipe", "<p>Claire Martin, cofondatrice et CEO.</p><p>Paul Dubois, cofondateur et CTO.</p>"
                    "<p>Nous sommes 25 personnes.</p>", NAV),
    "/presse": page("Presse", "<p>Quantix a levé 12 millions d'euros en Série A en mars 2024 auprès de Elaia.</p>"
                    "<p>Quantix détient 8 brevets sur ses sources de photons.</p>", NAV),
    "/carrieres": page("Carrières", "<p>Nous recrutons 6 ingénieurs.</p>", NAV),
    "/mentions-legales": page("Mentions légales", "<p>Quantix SAS, capital de 50 000 €, "
                              f"RCS Grenoble {GOOD_SIREN[:3]} {GOOD_SIREN[3:6]} {GOOD_SIREN[6:]}.</p>", NAV),
}
ROBOTS = "User-agent: *\nDisallow: /login\n"


def registry_result(siren: str, name: str, created: str, active: bool, city: str, officers: list[tuple[str, str]]):
    return {
        "siren": siren, "nom_complet": name, "nom_raison_sociale": name, "date_creation": created,
        "etat_administratif": "A" if active else "C", "nature_juridique": "5710",
        "activite_principale": "72.19Z", "tranche_effectif_salarie": "12", "categorie_entreprise": "PME",
        "siege": {"libelle_commune": city, "code_postal": "38000", "adresse": "1 rue de la Science"},
        "dirigeants": [{"nom": n, "prenoms": p, "qualite": "Président", "type_dirigeant": "personne physique"}
                       for p, n in officers],
        "finances": {"2024": {"ca": 1200000, "resultat_net": -3000000}},
    }


REGISTRY = {
    GOOD_SIREN: registry_result(GOOD_SIREN, "QUANTIX", "2021-03-15", True, "GRENOBLE",
                                [("CLAIRE", "MARTIN"), ("PAUL", "DUBOIS")]),
    WRONG_SIREN: registry_result(WRONG_SIREN, "QUANTIX CONSEIL", "2019-06-01", False, "LYON",
                                 [("JEAN", "DUPONT")]),
}

GITHUB = [{"name": "photon-sim", "stargazers_count": 120, "language": "Python", "fork": False,
           "pushed_at": "2024-11-02T10:00:00Z", "description": "Photon simulator"}]


def handler(request: httpx.Request) -> httpx.Response:
    url = urlparse(str(request.url))
    if url.netloc == "recherche-entreprises.api.gouv.fr":
        q = parse_qs(url.query).get("q", [""])[0].lower()
        if q in REGISTRY:
            results = [REGISTRY[q]]
        elif "quantix" in q:
            results = [REGISTRY[WRONG_SIREN], REGISTRY[GOOD_SIREN]]
        else:
            results = []
        return httpx.Response(200, json={"results": results, "total_results": len(results)})
    if url.netloc == "api.github.com":
        if "/orgs/quantix-labs/repos" in url.path:
            return httpx.Response(200, json=GITHUB)
        return httpx.Response(404, json={"message": "Not Found"})
    if url.netloc == "www.quantix.fr":
        if url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        path = url.path.rstrip("/") or "/"
        if path in PAGES:
            return httpx.Response(200, text=PAGES[path], headers={"content-type": "text/html"})
        return httpx.Response(404, text="not found")
    return httpx.Response(404, text="unknown host")


@pytest.fixture
def fetcher(tmp_path) -> Fetcher:
    return Fetcher(cache_dir=tmp_path, delay=0, transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    """Each test gets its own model cache."""
    import scout.llm as llm

    monkeypatch.setattr(llm, "_cache", llm.SQLiteCache(tmp_path / "llm.sqlite"))


def dump(obj) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False)
