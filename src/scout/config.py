"""Settings: which models exist, how fast we may call them, and the research budget.

Everything that you may want to tune lives in this file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

# Read the .env file (API keys) from the current folder or its parents.
load_dotenv(find_dotenv(usecwd=True)) or load_dotenv()

# Gemini keys can be given under either name.
if os.getenv("GEMINI_API_KEY") and not os.getenv("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]


@dataclass(frozen=True)
class ModelSpec:
    """A model we can use, with its provider and limits.

    requests_per_second: how fast we allow ourselves to call it (free tiers are slow).
    price_in / price_out: paid list price in USD per 1M tokens, only used to
    *estimate* what a run would cost on a paid plan (free plans cost nothing).
    """

    provider: str  # "mistral", "google" or "fake"
    model_id: str
    requests_per_second: float
    price_in: float | None = None
    price_out: float | None = None
    note: str = ""


MODELS: dict[str, ModelSpec] = {
    # Mistral: since late 2026 the API needs a paid plan or prepaid credits (the free plan has no API).
    "mistral-small-latest": ModelSpec(
        "mistral", "mistral-small-latest", 0.9, 0.15, 0.60, "Mistral Small 4 (needs paid API access)"
    ),
    "mistral-large-latest": ModelSpec(
        "mistral", "mistral-large-latest", 0.9, None, None, "May not be included in the free plan"
    ),
    # Gemini free tier: Flash-Lite ~15 requests/min and ~500/day (Dec 2026 readings).
    "gemini-3.5-flash-lite": ModelSpec(
        "google", "gemini-3.5-flash-lite", 0.22, 0.30, 2.50, "Main model (free tier ~500 requests/day)"
    ),
    # Gemini 3.8 Flash free tier: only ~5 requests/min and ~20/day. Demos only.
    "gemini-3.8-flash": ModelSpec(
        "google", "gemini-3.8-flash", 0.07, 1.50, 7.50, "Free tier ~20 requests/day: demos only"
    ),
    # Gemma 4: Google's open-weight model, free through the same Gemini API key.
    "gemma-4-31b-it": ModelSpec(
        "google", "gemma-4-31b-it", 0.4, None, None, "Open-weight model (free via the Gemini API key)"
    ),
    # Offline scripted model: no API key, no cost. For tests and first runs.
    "fake": ModelSpec("fake", "fake", 1000.0, 0.0, 0.0, "Offline scripted model"),
}

DEFAULT_MODEL = os.getenv("SCOUT_MODEL", "gemini-3.5-flash-lite")


def get_model_spec(name: str) -> ModelSpec:
    """Find a model by name. Unknown names can be written 'provider:model_id'."""
    if name in MODELS:
        return MODELS[name]
    if ":" in name:
        provider, model_id = name.split(":", 1)
        rps = 0.9 if provider == "mistral" else 0.2
        return ModelSpec(provider, model_id, rps)
    known = ", ".join(MODELS)
    raise ValueError(f"Unknown model '{name}'. Known models: {known} (or 'mistral:<id>', 'google:<id>')")


@dataclass
class Budget:
    """How much the agents are allowed to read and do for one company."""

    max_pages: int = 8  # website pages read, homepage included
    link_rounds: int = 2  # how many times the web agent may pick new links
    links_per_round: int = 4
    page_chars: int = 6000  # characters kept per page
    total_chars: int = 40000  # characters of website text sent to the extractor
    resolver_steps: int = 6  # max model turns for the entity-resolution agent
    single_agent_steps: int = 14  # max model turns for the single-agent baseline


CACHE_DIR = Path(os.getenv("SCOUT_CACHE_DIR", ".cache"))
USER_AGENT = os.getenv(
    "SCOUT_USER_AGENT",
    "StartupScoutBot/0.1 (research project; respects robots.txt)",
)
