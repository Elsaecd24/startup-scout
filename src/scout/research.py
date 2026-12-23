"""One function to research one startup: research(name, website, model, mode)."""

from __future__ import annotations

import os
import traceback
from typing import Callable

from .agents import Deps, build_graph
from .config import DEFAULT_MODEL, Budget
from .fetch import Fetcher, normalize_url
from .llm import RunStats, UsageTracker, current_stats, make_llm
from .tools import ResearchContext

STEP_LABELS = {
    "web_researcher": "Reading the website",
    "entity_resolver": "Identifying the legal entity in the registry",
    "profile_extractor": "Extracting sourced facts",
    "single_agent": "Single agent researching (website + registry)",
    "verifier": "Checking every claim against its source",
    "memo_writer": "Writing the memo",
}


def research(
    name: str,
    website: str,
    model: str = DEFAULT_MODEL,
    mode: str = "multi",
    budget: Budget | None = None,
    use_cache: bool = True,
    fetcher: Fetcher | None = None,
    on_step: Callable[[str, dict], None] | None = None,
) -> dict:
    """Research a startup and return everything found (profile, registry, checks, memo, stats).

    on_step(node_name, node_output) is called after each step (used by the web demo).
    Errors are caught and returned in result['error'] so a batch evaluation keeps going.
    """
    budget = budget or Budget()
    stats = RunStats(model=model)
    token = current_stats.set(stats)
    state: dict = {}
    error = None
    try:
        llm = make_llm(model, use_cache=use_cache)
        ctx = ResearchContext(fetcher or Fetcher(), name, website, budget)
        deps = Deps(llm=llm, ctx=ctx, budget=budget, github_token=os.getenv("GITHUB_TOKEN"))
        graph = build_graph(mode, deps)
        config = {"callbacks": [UsageTracker(stats)], "recursion_limit": 25}
        for kind, chunk in graph.stream({"name": name, "website": normalize_url(website), "log": []},
                                        config=config, stream_mode=["updates", "values"]):
            if kind == "values":
                state = chunk
            elif on_step:
                for node, output in chunk.items():
                    on_step(node, output or {})
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
        state.setdefault("log", []).append("ERROR " + traceback.format_exc(limit=3))
    finally:
        stats.finish()
        current_stats.reset(token)

    return {
        "name": name,
        "website": normalize_url(website),
        "mode": mode,
        "model": model,
        "error": error,
        "resolution": state.get("resolution"),
        "registry": state.get("registry"),
        "profile": state.get("profile"),
        "annotated_profile": state.get("annotated_profile"),
        "checks": state.get("checks", []),
        "grounding": state.get("grounding", {}),
        "github": state.get("github"),
        "memo": state.get("memo", ""),
        "sources": state.get("sources", []),
        "pages": [{"url": p["url"], "title": p["title"]} for p in state.get("pages", [])],
        "siren_candidates": state.get("siren_candidates", []),
        "log": state.get("log", []),
        "stats": stats.to_dict(),
    }
