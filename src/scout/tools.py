"""Tools the agents can call. Each tool is a plain Python function the model can ask to run.

The ResearchContext remembers every page read and every registry record seen during one
research run, so the verifier can later check the evidence against the real page text.
"""

from __future__ import annotations

import threading

from langchain_core.tools import BaseTool, tool

from .config import Budget
from .fetch import Fetcher, Page, normalize_url, site_key
from .registry import RegistryRecord, get_by_siren, search_registry


class ResearchContext:
    def __init__(self, fetcher: Fetcher, name: str, website: str, budget: Budget):
        self.fetcher = fetcher
        self.name = name
        self.website = normalize_url(website)
        self.budget = budget
        self.pages: dict[str, Page] = {}
        self.registry: dict[str, RegistryRecord] = {}
        self._lock = threading.Lock()

    def same_site(self, url: str) -> bool:
        return site_key(url) == site_key(self.website)

    def read(self, url: str) -> Page | None:
        """Read a page of the startup's website, within the page budget."""
        url = normalize_url(url)
        with self._lock:
            if url in self.pages:
                return self.pages[url]
            if self.count() >= self.budget.max_pages or not self.same_site(url):
                return None
        page = self.fetcher.get_page(url)
        if page:
            page.text = page.text[: self.budget.page_chars]
            with self._lock:
                self.pages[url] = page
                if page.url != url:  # redirects: remember both addresses
                    self.pages.setdefault(page.url, page)
        return page

    def remember(self, records: list[RegistryRecord]) -> None:
        with self._lock:
            for r in records:
                self.registry[r.siren] = r

    def count(self) -> int:
        """Number of distinct pages read (a redirected page is stored under two addresses)."""
        return len({id(p) for p in self.pages.values()})

    def page_list(self) -> list[Page]:
        unique: dict[int, Page] = {}
        for p in self.pages.values():
            unique[id(p)] = p
        return list(unique.values())


def format_page(page: Page, max_links: int = 40) -> str:
    links = "\n".join(f"- {link.url} ({link.text})" for link in page.links[:max_links])
    return f"URL: {page.url}\nTITLE: {page.title}\n{page.text}\n\nLINKS ON THIS PAGE:\n{links}"


def make_tools(ctx: ResearchContext) -> dict[str, BaseTool]:
    """Build the tools, bound to this research run."""

    @tool
    def read_page(url: str) -> str:
        """Read one page of the startup's own website and return its text and links.
        Only pages of the startup's website can be read, within a page budget."""
        if not ctx.same_site(url):
            return f"Refused: {url} is not on the startup's website ({ctx.website})."
        with ctx._lock:
            budget_left = ctx.budget.max_pages - ctx.count()
        if budget_left <= 0 and normalize_url(url) not in ctx.pages:
            return "Page budget reached: stop reading pages and give your answer."
        page = ctx.read(url)
        if not page:
            return f"Could not read {url} (missing, not HTML, or blocked by robots.txt)."
        return format_page(page)

    @tool
    def search_registry_tool(query: str) -> str:
        """Search the official French company registry (data.gouv.fr) by company name, brand,
        founder name or SIREN. Returns up to 5 matching legal entities with their SIREN."""
        records = search_registry(ctx.fetcher, query, limit=5)
        ctx.remember(records)
        if not records:
            return f"No company found for '{query}'."
        return "\n".join(f"{i + 1}. {r.summary()}" for i, r in enumerate(records))

    @tool
    def get_company_by_siren(siren: str) -> str:
        """Get the official registry record of one French company from its 9-digit SIREN number."""
        record = get_by_siren(ctx.fetcher, siren)
        if not record:
            return f"No company with SIREN {siren}."
        ctx.remember([record])
        return record.summary()

    search_registry_tool.name = "search_registry"
    return {
        "read_page": read_page,
        "search_registry": search_registry_tool,
        "get_company_by_siren": get_company_by_siren,
    }
