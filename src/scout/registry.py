"""French company registry: the free 'API Recherche d'entreprises' (data.gouv.fr).

No key is needed. The registry is our source of truth for legal facts:
SIREN, legal name, creation date, head office, officers (dirigeants), headcount range.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .fetch import Fetcher

API_URL = "https://recherche-entreprises.api.gouv.fr/search"
PUBLIC_PAGE = "https://annuaire-entreprises.data.gouv.fr/entreprise/{siren}"

HEADCOUNT = {
    "NN": "non employeur", "00": "0 salarié", "01": "1-2", "02": "3-5", "03": "6-9",
    "11": "10-19", "12": "20-49", "21": "50-99", "22": "100-199", "31": "200-249",
    "32": "250-499", "41": "500-999", "42": "1000-1999", "51": "2000-4999",
    "52": "5000-9999", "53": "10000+",
}
LEGAL_FORMS = {
    "5710": "SAS", "5720": "SASU", "5499": "SARL", "5498": "EURL",
    "5599": "SA (conseil d'administration)", "5699": "SA (directoire)",
    "9220": "Association", "1000": "Entrepreneur individuel",
}


@dataclass
class Officer:
    name: str
    role: str
    is_company: bool = False


@dataclass
class RegistryRecord:
    siren: str
    name: str
    legal_name: str = ""
    acronym: str = ""
    creation_date: str = ""
    active: bool = True
    insolvency: str = ""  # 'procédure collective' status if any
    city: str = ""
    postal_code: str = ""
    address: str = ""
    activity_code: str = ""
    legal_form: str = ""
    category: str = ""  # PME / ETI / GE
    headcount: str = ""
    headcount_year: str = ""
    officers: list[Officer] = field(default_factory=list)
    finances: list[dict] = field(default_factory=list)  # [{year, revenue, net_income}]

    @property
    def url(self) -> str:
        return PUBLIC_PAGE.format(siren=self.siren)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["url"] = self.url
        return data

    def summary(self) -> str:
        """Short text version for the language model."""
        officers = "; ".join(f"{o.name} ({o.role})" for o in self.officers[:6]) or "n/a"
        status = "active" if self.active else "CLOSED"
        if self.insolvency:
            status += f", insolvency procedure: {self.insolvency}"
        return (
            f"SIREN {self.siren} | {self.name} (legal name: {self.legal_name or self.name}) | "
            f"created {self.creation_date or '?'} | {status} | {self.city} {self.postal_code} | "
            f"activity {self.activity_code} | {self.legal_form} | headcount {self.headcount or '?'} | "
            f"officers: {officers}"
        )


def _parse(result: dict) -> RegistryRecord:
    siege = result.get("siege") or {}
    officers = []
    for d in result.get("dirigeants") or []:
        if d.get("type_dirigeant") == "personne morale":
            officers.append(Officer(d.get("denomination") or "?", d.get("qualite") or "", True))
        else:
            name = " ".join(x for x in [d.get("prenoms"), d.get("nom")] if x)
            officers.append(Officer(name.title(), d.get("qualite") or ""))
    finances = []
    for year, f in sorted((result.get("finances") or {}).items(), reverse=True):
        finances.append({"year": year, "revenue": (f or {}).get("ca"), "net_income": (f or {}).get("resultat_net")})
    bodacc = result.get("bodacc") or {}
    procedure = (bodacc.get("procedure_collective") or {}).get("statut") or ""
    code = result.get("tranche_effectif_salarie") or ""
    return RegistryRecord(
        siren=result.get("siren", ""),
        name=result.get("nom_complet") or "",
        legal_name=result.get("nom_raison_sociale") or "",
        acronym=result.get("sigle") or "",
        creation_date=result.get("date_creation") or "",
        active=(result.get("etat_administratif") or "A") == "A",
        insolvency=procedure,
        city=siege.get("libelle_commune") or siege.get("commune") or "",
        postal_code=siege.get("code_postal") or "",
        address=siege.get("adresse") or "",
        activity_code=result.get("activite_principale") or "",
        legal_form=LEGAL_FORMS.get(result.get("nature_juridique") or "", result.get("nature_juridique") or ""),
        category=result.get("categorie_entreprise") or "",
        headcount=HEADCOUNT.get(code, code),
        headcount_year=result.get("annee_tranche_effectif_salarie") or "",
        officers=officers,
        finances=finances,
    )


def search_registry(fetcher: Fetcher, query: str, limit: int = 5) -> list[RegistryRecord]:
    """Full-text search by name (brand or legal name), SIREN or officer name."""
    data = fetcher.get_json(API_URL, params={"q": query, "page": 1, "per_page": limit})
    if not isinstance(data, dict):
        return []
    return [_parse(r) for r in (data.get("results") or [])[:limit]]


def get_by_siren(fetcher: Fetcher, siren: str) -> RegistryRecord | None:
    siren = "".join(c for c in siren if c.isdigit())
    if len(siren) != 9:
        return None
    for record in search_registry(fetcher, siren, limit=3):
        if record.siren == siren:
            return record
    return None
