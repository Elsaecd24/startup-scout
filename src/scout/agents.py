"""The two research strategies, built with LangGraph.

MULTI-AGENT (mode="multi")                       SINGLE-AGENT baseline (mode="single")

  web_researcher  (picks pages to read)            single_agent  (one agent, all tools,
        |                                                         decides everything)
   +----+-----------------+                                  |
   |                      |                                  |
 entity_resolver    profile_extractor                        |
 (registry agent)   (structured facts)                       |
   |                      |                                  |
   +----------+-----------+                                  |
              |                                              |
          verifier  (no model: checks evidence + registry) <-+
              |
        memo_writer  (French investment memo)

The two specialised branches run in parallel. Comparing both strategies on the same
startups (accuracy, invented facts, cost, time) is the point of the evaluation.
"""

from __future__ import annotations

import json
import operator
import re
from dataclasses import dataclass
from typing import Annotated, Callable, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from . import prompts
from .config import Budget
from .llm import call_with_retry
from .registry import RegistryRecord, get_by_siren
from .schemas import EntityResolution, LinkSelection, SingleAgentAnswer, WebProfile
from .signals import find_siren_candidates, github_activity, github_org_from_links
from .tools import ResearchContext, make_tools
from .verify import verify

LEGAL_WORDS = ("mentions", "legal", "imprint", "impressum", "cgu", "conditions")  # best first


class ScoutState(TypedDict, total=False):
    name: str
    website: str
    pages: list[dict]
    siren_candidates: list[dict]
    github: dict | None
    resolution: dict | None
    registry: dict | None
    raw_profile: dict | None
    profile: dict | None
    annotated_profile: dict | None
    checks: list[dict]
    grounding: dict
    memo: str
    sources: list[str]
    log: Annotated[list[str], operator.add]  # several nodes append to it, even in parallel


@dataclass
class Deps:
    llm: BaseChatModel
    ctx: ResearchContext
    budget: Budget
    github_token: str | None = None


# ------------------------------------------------------------------ helpers
def structured(llm: BaseChatModel, schema, messages):
    """Ask the model for an answer that fits `schema` (a Pydantic class); retry if busy."""
    return call_with_retry(lambda: llm.with_structured_output(schema).invoke(messages))


def transcript(messages) -> str:
    """Write an agent conversation as plain text.

    The final structured answer is asked on this text rather than on the raw tool-call
    messages: every provider accepts it, whatever tools were declared during the loop."""
    lines = []
    for m in messages:
        if isinstance(m, HumanMessage):
            lines.append(f"TASK:\n{m.text}")
        elif isinstance(m, AIMessage):
            if m.text.strip():
                lines.append(f"AGENT:\n{m.text}")
            for call in m.tool_calls:
                lines.append(f"AGENT CALLS {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
        elif isinstance(m, ToolMessage):
            lines.append(f"RESULT of {m.name}:\n{m.text}")
    return "\n\n".join(lines)


def final_answer(llm: BaseChatModel, schema, system: str, messages, instruction: str):
    return structured(llm, schema, [SystemMessage(system),
                                    HumanMessage(f"{transcript(messages)}\n\n---\n{instruction}")])


def react_agent(llm: BaseChatModel, tools: list, max_steps: int):
    """The classic agent loop as a small LangGraph graph:
    the model either calls tools (then sees their results and continues) or answers (end).
    `max_steps` caps the number of model turns so an agent can never loop forever."""
    llm_with_tools = llm.bind_tools(tools)

    def agent(state: MessagesState):
        turns = sum(isinstance(m, AIMessage) for m in state["messages"])
        if turns >= max_steps:
            return {"messages": [AIMessage(content="Step budget reached, stopping here.")]}
        return {"messages": [call_with_retry(lambda: llm_with_tools.invoke(state["messages"]))]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition)  # tool calls -> "tools", otherwise END
    graph.add_edge("tools", "agent")
    return graph.compile()


def _registry_record(deps: Deps, siren: str | None) -> RegistryRecord | None:
    if not siren:
        return None
    siren = re.sub(r"\D", "", siren)
    return deps.ctx.registry.get(siren) or get_by_siren(deps.ctx.fetcher, siren)


def _github(deps: Deps) -> dict | None:
    org = github_org_from_links(deps.ctx.page_list())
    return github_activity(deps.ctx.fetcher, org, deps.github_token) if org else None


def _legal_notice_link(links: dict[str, str]) -> str | None:
    """The most likely legal-notice page among the links (mentions légales first)."""
    scored = []
    for url, text in links.items():
        haystack = (url + " " + text).lower()
        rank = next((i for i, word in enumerate(LEGAL_WORDS) if word in haystack), None)
        if rank is not None:
            scored.append((rank, url))
    return min(scored)[1] if scored else None


def _site_summary(deps: Deps) -> str:
    pages = deps.ctx.page_list()
    if not pages:
        return "(website could not be read)"
    home = pages[0]
    return f"{home.title}\n{home.text[:600]}"


# ------------------------------------------------------------------ multi-agent nodes
def make_web_researcher(deps: Deps) -> Callable:
    def web_researcher(state: ScoutState) -> dict:
        ctx, budget = deps.ctx, deps.budget
        home = ctx.read(ctx.website)
        if not home:
            return {"pages": [], "siren_candidates": [], "github": None,
                    "log": [f"web_researcher: could not read {ctx.website}"]}
        log = [f"web_researcher: homepage read ({home.title[:60]})"]
        for round_no in range(budget.link_rounds):
            remaining = budget.max_pages - len(ctx.page_list())
            if remaining <= 0:
                break
            links: dict[str, str] = {}
            for page in ctx.page_list():
                for link in page.links:
                    if link.url not in ctx.pages and link.url not in links:
                        links[link.url] = link.text
            if not links:
                break
            k = min(budget.links_per_round, remaining)
            prompt = prompts.LINK_SELECTION.format(
                name=ctx.name, k=k,
                read="\n".join(f"- {u}" for u in ctx.pages) or "(none)",
                links="\n".join(f"- {u} ({t})" for u, t in list(links.items())[:80]),
            )
            choice = structured(deps.llm, LinkSelection, [HumanMessage(prompt)])
            known = {u.rstrip("/"): u for u in links}
            # never trust invented URLs: keep only links that really are on the site
            urls = list(dict.fromkeys(known[u.strip().rstrip("/")] for u in (choice.urls if choice else [])
                                      if u.strip().rstrip("/") in known))[:k]
            if round_no == 0:  # safety net: always read the legal notice, it holds the SIREN
                legal = _legal_notice_link(links)
                if legal and legal not in urls:
                    urls = [legal] + urls[: k - 1]
            for url in urls:
                ctx.read(url)
            log.append(f"web_researcher: round {round_no + 1}, read {len(urls)} page(s)")
        pages = ctx.page_list()
        candidates = find_siren_candidates(pages)
        github = _github(deps)
        log.append(f"web_researcher: {len(pages)} pages, {len(candidates)} SIREN candidate(s)"
                   + (f", GitHub org {github['org']}" if github else ""))
        return {"pages": [p.to_dict() for p in pages], "siren_candidates": candidates,
                "github": github, "log": log}

    return web_researcher


def make_entity_resolver(deps: Deps) -> Callable:
    def entity_resolver(state: ScoutState) -> dict:
        tools = make_tools(deps.ctx)
        agent = react_agent(deps.llm, [tools["search_registry"], tools["get_company_by_siren"]],
                            deps.budget.resolver_steps)
        candidates = "\n".join(
            f"- {c['siren']} (on {c['source_url']}): ...{c['context']}..." for c in state.get("siren_candidates", [])
        ) or "(none found)"
        system = prompts.RESOLVER_SYSTEM.format(max_calls=4)
        messages = [
            SystemMessage(system),
            HumanMessage(prompts.RESOLVER_TASK.format(
                name=deps.ctx.name, website=deps.ctx.website, candidates=candidates,
                site_summary=_site_summary(deps))),
        ]
        out = agent.invoke({"messages": messages}, config={"recursion_limit": 2 * deps.budget.resolver_steps + 5})
        answer = final_answer(deps.llm, EntityResolution, system, out["messages"], prompts.RESOLVER_FINAL)
        resolution = answer.model_dump() if answer else {"siren": None, "confidence": "low", "rationale": "no answer"}
        record = _registry_record(deps, resolution.get("siren"))
        tool_calls = sum(len(m.tool_calls) for m in out["messages"] if isinstance(m, AIMessage))
        return {"resolution": resolution, "registry": record.to_dict() if record else None,
                "log": [f"entity_resolver: {tool_calls} registry call(s) -> SIREN {resolution.get('siren')} "
                        f"({resolution.get('confidence')})"]}

    return entity_resolver


def pages_for_prompt(deps: Deps) -> str:
    parts, used = [], 0
    for page in deps.ctx.page_list():
        block = f"=== SOURCE: {page.url} ===\nTITLE: {page.title}\n{page.text}\n"
        if used + len(block) > deps.budget.total_chars:
            block = block[: max(0, deps.budget.total_chars - used)]
        if not block:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def make_profile_extractor(deps: Deps) -> Callable:
    def profile_extractor(state: ScoutState) -> dict:
        if not deps.ctx.pages:
            return {"raw_profile": None, "log": ["profile_extractor: nothing to read"]}
        messages = [
            SystemMessage(prompts.EXTRACTOR_SYSTEM.format(name=deps.ctx.name)),
            HumanMessage(prompts.EXTRACTOR_TASK.format(name=deps.ctx.name, website=deps.ctx.website,
                                                       pages=pages_for_prompt(deps))),
        ]
        profile = structured(deps.llm, WebProfile, messages)
        return {"raw_profile": profile.model_dump() if profile else None,
                "log": ["profile_extractor: profile extracted" if profile else "profile_extractor: no answer"]}

    return profile_extractor


# ------------------------------------------------------------------ single-agent baseline
def make_single_agent(deps: Deps) -> Callable:
    def single_agent(state: ScoutState) -> dict:
        ctx = deps.ctx
        tools = list(make_tools(ctx).values())
        agent = react_agent(deps.llm, tools, deps.budget.single_agent_steps)
        system = prompts.SINGLE_SYSTEM.format(name=ctx.name, website=ctx.website, max_pages=deps.budget.max_pages)
        messages = [SystemMessage(system), HumanMessage(f"Research {ctx.name} ({ctx.website}).")]
        out = agent.invoke({"messages": messages},
                           config={"recursion_limit": 2 * deps.budget.single_agent_steps + 5})
        answer = final_answer(deps.llm, SingleAgentAnswer, system, out["messages"], prompts.SINGLE_FINAL)
        resolution = answer.resolution.model_dump() if answer else {"siren": None, "confidence": "low",
                                                                      "rationale": "no answer"}
        record = _registry_record(deps, resolution.get("siren"))
        pages = ctx.page_list()
        tool_calls = sum(len(m.tool_calls) for m in out["messages"] if isinstance(m, AIMessage))
        return {
            "pages": [p.to_dict() for p in pages],
            "siren_candidates": find_siren_candidates(pages),
            "github": _github(deps),
            "resolution": resolution,
            "registry": record.to_dict() if record else None,
            "raw_profile": answer.profile.model_dump() if answer else None,
            "log": [f"single_agent: {tool_calls} tool call(s), {len(pages)} pages, SIREN {resolution.get('siren')}"],
        }

    return single_agent


# ------------------------------------------------------------------ shared nodes
def make_verifier(deps: Deps) -> Callable:
    def verifier(state: ScoutState) -> dict:
        record = _registry_record(deps, (state.get("resolution") or {}).get("siren"))
        result = verify(state.get("raw_profile"), deps.ctx.page_list(), record, state.get("resolution"))
        g = result["grounding"]
        return {"profile": result["profile"], "annotated_profile": result["annotated"],
                "checks": result["checks"], "grounding": g,
                "log": [f"verifier: {g['grounded']}/{g['claims']} claims grounded"]}

    return verifier


def make_memo_writer(deps: Deps) -> Callable:
    def memo_writer(state: ScoutState) -> dict:
        sources: list[str] = []

        def ref(url: str) -> int:
            if url not in sources:
                sources.append(url)
            return sources.index(url) + 1

        profile = {}
        for key, value in (state.get("profile") or {}).items():
            if isinstance(value, list):
                profile[key] = [{"value": c["value"], "source": ref(c["source_url"])} for c in value]
            elif value:
                profile[key] = {"value": value["value"], "source": ref(value["source_url"])}
        registry = state.get("registry")
        reg = None
        if registry:
            reg = {k: registry.get(k) for k in ("siren", "name", "legal_name", "creation_date", "active",
                                               "insolvency", "city", "legal_form", "headcount", "finances")}
            reg["officers"] = [f"{o['name']} ({o['role']})" for o in registry.get("officers", [])[:6]]
            reg["source"] = ref(registry["url"])
        github = state.get("github")
        if github:
            github = {**github, "source": ref(github["url"])}
        data = {"profile": profile, "registry": reg, "github": github}
        messages = [
            SystemMessage(prompts.MEMO_SYSTEM.format(name=deps.ctx.name)),
            HumanMessage(prompts.MEMO_TASK.format(
                data=json.dumps(data, ensure_ascii=False, indent=1),
                sources="\n".join(f"[{i + 1}] {u}" for i, u in enumerate(sources)) or "(none)",
                checks="\n".join(f"- {c['level']}: {c['message']}" for c in state.get("checks", [])))),
        ]
        memo = call_with_retry(lambda: deps.llm.invoke(messages)).text.strip()
        memo += "\n\n### Sources\n" + "\n".join(f"[{i + 1}] {u}" for i, u in enumerate(sources))
        return {"memo": memo, "sources": sources, "log": ["memo_writer: memo written"]}

    return memo_writer


# ------------------------------------------------------------------ graphs
def build_graph(mode: str, deps: Deps):
    graph = StateGraph(ScoutState)
    graph.add_node("verifier", make_verifier(deps))
    graph.add_node("memo_writer", make_memo_writer(deps))
    if mode == "multi":
        graph.add_node("web_researcher", make_web_researcher(deps))
        graph.add_node("entity_resolver", make_entity_resolver(deps))
        graph.add_node("profile_extractor", make_profile_extractor(deps))
        graph.add_edge(START, "web_researcher")
        graph.add_edge("web_researcher", "entity_resolver")  # these two run in parallel
        graph.add_edge("web_researcher", "profile_extractor")
        graph.add_edge(["entity_resolver", "profile_extractor"], "verifier")  # waits for both
    elif mode == "single":
        graph.add_node("single_agent", make_single_agent(deps))
        graph.add_edge(START, "single_agent")
        graph.add_edge("single_agent", "verifier")
    else:
        raise ValueError("mode must be 'multi' or 'single'")
    graph.add_edge("verifier", "memo_writer")
    graph.add_edge("memo_writer", END)
    return graph.compile()
