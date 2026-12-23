"""The verifier: checks the model's claims without using a model.

1. Grounding: is the evidence sentence really on a page we read? If not, the claim may be
   invented, so it is removed from the final profile.
2. Cross-checks with the official registry: founding year, founders vs officers, city,
   company status (closed, insolvency).
"""

from __future__ import annotations

import copy
import re
import unicodedata

from rapidfuzz import fuzz

from .fetch import Page
from .registry import RegistryRecord
from .schemas import PROFILE_FIELDS

GROUNDING_THRESHOLD = 90  # similarity (0-100) needed between evidence and page text


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _url_key(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (url or "").strip()).rstrip("/").lower()


def evidence_on_page(evidence: str, page_text: str) -> bool:
    ev, text = _norm(evidence), _norm(page_text)
    if len(ev) < 8 or not text:
        return False
    if ev in text:
        return True
    return fuzz.partial_ratio(ev, text) >= GROUNDING_THRESHOLD


def check_claim(claim: dict, pages: list[Page]) -> tuple[bool, str]:
    """Return (grounded, note)."""
    by_url = {_url_key(p.url): p for p in pages}
    cited = by_url.get(_url_key(claim.get("source_url", "")))
    if cited and evidence_on_page(claim.get("evidence", ""), cited.text):
        return True, "evidence found on the cited page"
    for page in pages:
        if page is not cited and evidence_on_page(claim.get("evidence", ""), page.text):
            return True, f"evidence found on another page ({page.url})"
    return False, "evidence NOT found on any page read"


def _same_person(a: str, b: str) -> bool:
    return fuzz.token_set_ratio(_norm(a), _norm(b)) >= 85


def verify(raw_profile: dict | None, pages: list[Page], record: RegistryRecord | None,
           resolution: dict | None) -> dict:
    """Return {'profile', 'annotated', 'checks', 'grounding'}."""
    raw = copy.deepcopy(raw_profile or {})
    verified: dict = {}
    total = grounded = 0
    for name in PROFILE_FIELDS:
        value = raw.get(name)
        items = value if isinstance(value, list) else ([value] if value else [])
        kept = []
        for claim in items:
            ok, note = check_claim(claim, pages)
            claim["grounded"], claim["check"] = ok, note
            total += 1
            grounded += ok
            if ok:
                kept.append(claim)
        verified[name] = kept if isinstance(value, list) else (kept[0] if kept else None)

    checks: list[dict] = []

    def add(level: str, message: str) -> None:
        checks.append({"level": level, "message": message})

    if not pages:
        add("alert", "No page of the website could be read (site down, JavaScript-only or blocked).")
    removed = total - grounded
    if removed:
        add("warning", f"{removed} claim(s) removed: their evidence was not found on the pages read.")
    elif total:
        add("ok", f"All {total} claims are backed by a sentence found on the website.")

    if not record:
        if resolution and resolution.get("siren"):
            add("warning", f"SIREN {resolution['siren']} proposed but not found in the registry.")
        else:
            add("warning", "Legal entity not identified: registry facts unavailable.")
    else:
        conf = (resolution or {}).get("confidence", "?")
        add("ok" if conf == "high" else "info", f"Legal entity: {record.name} (SIREN {record.siren}), confidence {conf}.")
        if not record.active:
            add("alert", "The registry lists this company as CLOSED.")
        if record.insolvency:
            add("alert", f"Insolvency procedure in the registry: {record.insolvency}.")
        year = (verified.get("founding_year") or {}).get("value", "")
        if year and record.creation_date:
            m = re.search(r"(19|20)\d\d", year)
            if m and abs(int(m.group(0)) - int(record.creation_date[:4])) > 1:
                add("warning", f"Website says founded in {m.group(0)}, registry creation date is "
                               f"{record.creation_date} (different entity, or holding created later?).")
            elif m:
                add("ok", f"Founding year {m.group(0)} consistent with registry ({record.creation_date}).")
        founders = [c["value"] for c in verified.get("founders") or []]
        people = [o.name for o in record.officers if not o.is_company]
        if founders and people:
            matched = [f for f in founders if any(_same_person(f, p) for p in people)]
            if matched:
                add("ok", f"Founder(s) also registered as officers: {', '.join(matched)}.")
            else:
                add("info", "No founder named on the website appears among the registered officers.")
        city = (verified.get("headquarters") or {}).get("value", "")
        if city and record.city and fuzz.partial_ratio(_norm(record.city), _norm(city)) < 80:
            add("info", f"Website mentions {city}, registry head office is in {record.city}.")

    return {
        "profile": verified,
        "annotated": raw,
        "checks": checks,
        "grounding": {"claims": total, "grounded": grounded, "rate": round(grounded / total, 3) if total else None},
    }
