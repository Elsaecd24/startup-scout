"""Language models: creation, speed limits, cache, retries and usage tracking.

- One speed limiter per provider, shared by all agents, so parallel agents never
  exceed the free-tier limits together.
- A SQLite cache: the same question to the same model is answered from disk, so
  re-running a company costs nothing.
- Retries with growing waits when the provider says "too many requests" (429).
- RunStats counts calls, tokens, cache hits and time for each research run.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import os
import sqlite3
import sys
import threading
import types
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, TypeVar

from langchain_core.caches import BaseCache
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.load import dumps, loads
from langchain_core.rate_limiters import InMemoryRateLimiter

from .config import CACHE_DIR, ModelSpec, get_model_spec

T = TypeVar("T")


# ---------------------------------------------------------------- usage tracking
@dataclass
class RunStats:
    model: str = ""
    llm_calls: int = 0  # every call, cached or not
    cache_hits: int = 0  # calls answered from the cache (free, instant)
    input_tokens: int = 0
    output_tokens: int = 0
    retries: int = 0
    started: float = field(default_factory=time.monotonic)
    seconds: float = 0.0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def api_calls(self) -> int:
        return self.llm_calls - self.cache_hits

    def estimated_cost_usd(self, spec: ModelSpec) -> float | None:
        """What this run would cost at paid list prices (the free plan costs 0)."""
        if spec.price_in is None or spec.price_out is None:
            return None
        return round(self.input_tokens / 1e6 * spec.price_in + self.output_tokens / 1e6 * spec.price_out, 6)

    def finish(self) -> None:
        self.seconds = round(time.monotonic() - self.started, 2)

    def to_dict(self) -> dict:
        spec = None
        try:
            spec = get_model_spec(self.model)
        except ValueError:
            pass
        return {
            "model": self.model,
            "llm_calls": self.llm_calls,
            "api_calls": self.api_calls,
            "cache_hits": self.cache_hits,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "retries": self.retries,
            "seconds": self.seconds,
            "estimated_cost_usd": self.estimated_cost_usd(spec) if spec else None,
        }


current_stats: contextvars.ContextVar[RunStats | None] = contextvars.ContextVar("current_stats", default=None)


class UsageTracker(BaseCallbackHandler):
    """LangChain callback: counts model calls and tokens into a RunStats."""

    def __init__(self, stats: RunStats):
        self.stats = stats

    def on_chat_model_start(self, serialized, messages, **kwargs: Any) -> None:
        with self.stats._lock:
            self.stats.llm_calls += 1

    def on_llm_end(self, response, **kwargs: Any) -> None:
        for gens in response.generations:
            for gen in gens:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
                with self.stats._lock:
                    self.stats.input_tokens += usage.get("input_tokens", 0) or 0
                    self.stats.output_tokens += usage.get("output_tokens", 0) or 0


# ---------------------------------------------------------------- cache
_VOLATILE = {"usage_metadata", "response_metadata"}


def _strip(obj):
    """Drop token counts and message ids (strings) but keep class paths (lists, also under 'id')."""
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items()
                if k not in _VOLATILE and not (k == "id" and isinstance(v, str))}
    if isinstance(obj, list):
        return [_strip(v) for v in obj]
    return obj


def cache_key(prompt: str, llm_string: str) -> str:
    """Same conversation => same key, even if token counts or message ids differ."""
    try:
        prompt = json.dumps(_strip(json.loads(prompt)), sort_keys=True)
    except (json.JSONDecodeError, TypeError):
        pass
    return hashlib.sha256((prompt + "\x00" + llm_string).encode("utf-8")).hexdigest()


class SQLiteCache(BaseCache):
    """Stores model answers on disk, keyed by (conversation, model settings)."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, value TEXT)")

    def lookup(self, prompt: str, llm_string: str):
        with self._lock, sqlite3.connect(self.path) as db:
            row = db.execute("SELECT value FROM answers WHERE key=?", (cache_key(prompt, llm_string),)).fetchone()
        if not row:
            return None
        stats = current_stats.get()
        if stats:
            with stats._lock:
                stats.cache_hits += 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return loads(row[0], allowed_objects="core")

    def update(self, prompt: str, llm_string: str, return_val) -> None:
        with self._lock, sqlite3.connect(self.path) as db:
            db.execute("INSERT OR REPLACE INTO answers VALUES (?, ?)", (cache_key(prompt, llm_string), dumps(return_val)))

    def clear(self, **kwargs: Any) -> None:
        with self._lock, sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM answers")


# ---------------------------------------------------------------- model factory
_limiters: dict[str, InMemoryRateLimiter] = {}
_cache: SQLiteCache | None = None


def _limiter(spec: ModelSpec) -> InMemoryRateLimiter:
    key = f"{spec.provider}:{spec.requests_per_second}"
    if key not in _limiters:
        _limiters[key] = InMemoryRateLimiter(
            requests_per_second=spec.requests_per_second, check_every_n_seconds=0.05, max_bucket_size=1
        )
    return _limiters[key]


def get_cache() -> SQLiteCache:
    global _cache
    if _cache is None:
        _cache = SQLiteCache(CACHE_DIR / "llm_cache.sqlite")
    return _cache


def _stub_tokenizers() -> None:
    """langchain-mistralai loads the compiled `tokenizers` library only for its embeddings, which
    this project does not use. On Windows, Smart App Control can block that unsigned DLL
    ("Une partie de cette application a été bloquée"). We register a harmless stand-in instead,
    so the DLL is never loaded."""
    if sys.modules.get("tokenizers") is None:
        stub = types.ModuleType("tokenizers")

        class Tokenizer:  # only referenced by Mistral embeddings, never called here
            @classmethod
            def from_pretrained(cls, *args, **kwargs):
                raise RuntimeError("tokenizers is disabled in this project")

        stub.Tokenizer = Tokenizer
        sys.modules["tokenizers"] = stub


def make_llm(model_name: str, *, use_cache: bool = True, temperature: float = 0.0) -> BaseChatModel:
    """Create the chat model called `model_name` (see config.MODELS)."""
    spec = get_model_spec(model_name)
    cache: BaseCache | bool = get_cache() if use_cache else False
    needed = {"mistral": "MISTRAL_API_KEY", "google": "GOOGLE_API_KEY"}.get(spec.provider)
    if needed and not os.getenv(needed):
        raise ValueError(f"{needed} is missing: copy .env.example to .env and paste your key in it "
                         f"(or use --model fake to try without a key).")
    if spec.provider == "fake":
        from .fake_llm import FakeChatModel

        return FakeChatModel(cache=cache)
    if spec.provider == "mistral":
        _stub_tokenizers()
        from langchain_mistralai import ChatMistralAI

        return ChatMistralAI(
            model=spec.model_id, temperature=temperature, max_retries=2, timeout=120,
            rate_limiter=_limiter(spec), cache=cache,
        )
    if spec.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=spec.model_id, temperature=temperature, max_retries=2, timeout=120,
            rate_limiter=_limiter(spec), cache=cache,
        )
    raise ValueError(f"Unknown provider '{spec.provider}'")


# ---------------------------------------------------------------- retries
RETRYABLE = ("429", "rate limit", "ratelimit", "too many requests", "resource_exhausted", "quota",
             "503", "overloaded", "unavailable", "timeout", "timed out", "502", "500")


def call_with_retry(fn: Callable[[], T], attempts: int = 6, first_wait: float = 4.0) -> T:
    """Run fn(); if the provider is busy or rate-limits us, wait and try again (4s, 8s, 16s...)."""
    wait = first_wait
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - provider SDKs raise many different types
            message = f"{type(exc).__name__} {exc}".lower()
            if any(k in message for k in ("perday", "per day", "per_day", "daily")):
                raise RuntimeError("Daily free quota reached for this model: wait until tomorrow "
                                   "or use another model (see `scout models`).") from exc
            if attempt == attempts or not any(k in message for k in RETRYABLE):
                raise
            stats = current_stats.get()
            if stats:
                with stats._lock:
                    stats.retries += 1
            time.sleep(min(wait, 60))
            wait *= 2
    raise RuntimeError("unreachable")