"""Polite web fetching with a disk cache.

- Every response is saved in .cache/http/, so a second run reads the same
  snapshot of the web: runs are reproducible and comparisons are fair.
- robots.txt is respected.
- HTML pages are turned into clean text plus a list of links.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.robotparser
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .config import CACHE_DIR, USER_AGENT

SKIP_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".mp4",
    ".mp3", ".css", ".js", ".ico", ".xml", ".json", ".woff", ".woff2",
)
INTERESTING_EXTERNAL = ("github.com", "linkedin.com/company", "welcometothejungle.com", "crunchbase.com")


@dataclass
class Link:
    url: str
    text: str


@dataclass
class Page:
    url: str
    title: str
    description: str
    text: str
    links: list[Link] = field(default_factory=list)  # same website
    external_links: list[Link] = field(default_factory=list)  # GitHub, LinkedIn...

    def to_dict(self) -> dict:
        return {"url": self.url, "title": self.title, "description": self.description, "text": self.text}


def site_key(url: str) -> str:
    """'https://www.pasqal.com/about' -> 'pasqal.com' (used to stay on the same website)."""
    host = urlparse(url).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def normalize_url(url: str) -> str:
    url = url.strip()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    url, _ = urldefrag(url)
    return url


def html_to_page(url: str, html: str) -> Page:
    """Turn raw HTML into a Page: title, meta description, readable text and links."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    description = ""
    for attrs in ({"name": "description"}, {"property": "og:description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            description = tag["content"].strip()
            break

    links: list[Link] = []
    external: list[Link] = []
    seen: set[str] = set()
    home = site_key(url)
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        absolute, _ = urldefrag(urljoin(url, href))
        if not absolute.startswith("http") or absolute in seen:
            continue
        seen.add(absolute)
        text = a.get_text(" ", strip=True)[:80]
        if site_key(absolute) == home:
            if not urlparse(absolute).path.lower().endswith(SKIP_EXTENSIONS):
                links.append(Link(absolute, text))
        elif any(k in absolute.lower() for k in INTERESTING_EXTERNAL):
            external.append(Link(absolute, text))

    for tag in soup(["script", "style", "noscript", "svg", "iframe", "form"]):
        tag.decompose()
    text = soup.get_text("\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    if description and description not in text:
        text = description + "\n" + text  # the meta description is often the best one-liner
    return Page(url=url, title=title, description=description, text=text, links=links, external_links=external)


class Fetcher:
    """Downloads pages and JSON, with cache, robots.txt and a small delay between requests.

    `transport` lets the tests plug in fake websites (httpx.MockTransport).
    """

    def __init__(
        self,
        cache_dir: Path | None = None,
        use_cache: bool = True,
        delay: float = 0.4,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
        respect_robots: bool = True,
    ):
        self.cache_dir = (cache_dir or CACHE_DIR) / "http"
        self.use_cache = use_cache
        self.delay = delay
        self.respect_robots = respect_robots
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._last_request = 0.0
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "fr,en;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )
        self.requests_made = 0

    # ---------- low level ----------
    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / (hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")

    def _get(self, url: str, params: dict | None = None, headers: dict | None = None) -> dict:
        """Return {'status', 'url', 'body'} for a GET request, from cache if possible."""
        key = url + "?" + json.dumps(params or {}, sort_keys=True)
        path = self._cache_path(key)
        if self.use_cache and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        wait = self.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()
        self.requests_made += 1
        try:
            resp = self.client.get(url, params=params, headers=headers)
            result = {"status": resp.status_code, "url": str(resp.url), "body": resp.text[:2_000_000]}
        except httpx.HTTPError as exc:
            result = {"status": 0, "url": url, "body": "", "error": f"{type(exc).__name__}: {exc}"}

        # Only cache answers that will not change if we retry (not network errors or 429/5xx).
        if self.use_cache and result["status"] and result["status"] < 500 and result["status"] != 429:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self._robots:
            res = self._get(base + "/robots.txt")
            parser = None
            if res["status"] == 200 and res["body"]:
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(res["body"].splitlines())
            self._robots[base] = parser
        parser = self._robots[base]
        return True if parser is None else parser.can_fetch(USER_AGENT, url)

    # ---------- high level ----------
    def get_page(self, url: str) -> Page | None:
        """Download one HTML page. Returns None if blocked, missing or not HTML."""
        url = normalize_url(url)
        if not self.allowed(url):
            return None
        res = self._get(url)
        if res["status"] != 200 or not res["body"]:
            return None
        body = res["body"]
        if "<html" not in body[:5000].lower() and "<body" not in body[:20000].lower():
            return None
        return html_to_page(res["url"], body)

    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None,
                 attempts: int = 3) -> dict | list | None:
        res = self._get(url, params=params, headers=headers)
        for attempt in range(1, attempts):  # busy or temporarily down: wait and retry (2s, 4s)
            if res["status"] not in (429, 502, 503, 504):
                break
            time.sleep(2 * attempt)
            res = self._get(url, params=params, headers=headers)
        if res["status"] != 200:
            return None
        try:
            return json.loads(res["body"])
        except json.JSONDecodeError:
            return None
