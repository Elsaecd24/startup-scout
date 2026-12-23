"""Deterministic helpers (no language model): SIREN numbers and GitHub activity.

French websites must publish their legal notice ("mentions légales") with the
company's SIREN/RCS number or VAT number. Finding it is the most reliable way to
identify the right legal entity, so we look for it with regular expressions and
check each number with the Luhn checksum that every SIREN satisfies.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .fetch import Fetcher, Page

_ID_CONTEXT = re.compile(
    r"(?:SIREN|SIRET|R\.?\s?C\.?\s?S\.?|immatricul\w*|registration number|company number)"
    r"[^\d]{0,60}((?:\d[\s\u00a0.]?){8}\d)",
    re.IGNORECASE,
)
_VAT = re.compile(r"\bFR\s?[0-9A-Z]{2}\s?(\d{3}\s?\d{3}\s?\d{3})\b")


def luhn_ok(number: str) -> bool:
    """True if the digits pass the Luhn checksum (all SIREN numbers do)."""
    digits = [int(c) for c in number]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def find_siren_candidates(pages: list[Page]) -> list[dict]:
    """Return [{'siren', 'source_url', 'context'}] found in the pages, most likely first."""
    found: dict[str, dict] = {}
    for page in pages:
        for regex in (_ID_CONTEXT, _VAT):
            for match in regex.finditer(page.text):
                digits = re.sub(r"\D", "", match.group(1))[:9]
                if len(digits) == 9 and luhn_ok(digits) and digits not in found:
                    start = max(0, match.start() - 80)
                    context = page.text[start : match.end() + 40].replace("\n", " ")
                    found[digits] = {"siren": digits, "source_url": page.url, "context": context}
    return list(found.values())


def github_org_from_links(pages: list[Page]) -> str | None:
    for page in pages:
        for link in page.external_links:
            parsed = urlparse(link.url)
            if parsed.netloc.lower().endswith("github.com"):
                parts = [p for p in parsed.path.split("/") if p]
                if parts and parts[0].lower() not in {"features", "about", "login", "sponsors", "orgs"}:
                    return parts[0]
    return None


def github_activity(fetcher: Fetcher, org: str, token: str | None = None) -> dict | None:
    """Public repositories of a GitHub organisation (or user): stars, languages, last push."""
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    repos = None
    for kind in ("orgs", "users"):
        repos = fetcher.get_json(
            f"https://api.github.com/{kind}/{org}/repos", params={"per_page": 100, "sort": "pushed"}, headers=headers
        )
        if isinstance(repos, list):
            break
    if not isinstance(repos, list):
        return None
    public = [r for r in repos if not r.get("fork")]
    top = sorted(public, key=lambda r: r.get("stargazers_count", 0), reverse=True)[:3]
    languages: dict[str, int] = {}
    for r in public:
        if r.get("language"):
            languages[r["language"]] = languages.get(r["language"], 0) + 1
    return {
        "org": org,
        "url": f"https://github.com/{org}",
        "public_repos": len(public),
        "total_stars": sum(r.get("stargazers_count", 0) for r in public),
        "last_push": max((r.get("pushed_at") or "" for r in public), default=""),
        "top_languages": sorted(languages, key=languages.get, reverse=True)[:3],
        "top_repos": [
            {"name": r.get("name"), "stars": r.get("stargazers_count", 0), "description": (r.get("description") or "")[:120]}
            for r in top
        ],
    }
