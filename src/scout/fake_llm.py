"""An offline, scripted 'language model' for tests and first runs (model name: "fake").

It needs no API key and costs nothing. It follows simple rules (regular expressions)
instead of thinking, so its answers are rough, but it exercises the whole pipeline:
tool calls, structured outputs and memo writing. Use it to check that everything is
wired correctly before spending real API calls.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

STRUCTURED = {"LinkSelection", "EntityResolution", "WebProfile", "SingleAgentAnswer"}
PRIORITY = ("mentions", "legal", "about", "a-propos", "propos", "team", "equipe", "story",
            "press", "presse", "news", "blog", "careers", "jobs", "recrut")
NAME = r"[A-ZÉ][a-zéèëïôç]+(?:[- ][A-ZÉ][a-zéèëïôç]+)?\s[A-ZÉ][A-Za-zéèëïôç\-]+"


def _text(messages: list[BaseMessage]) -> str:
    return "\n".join(m.content if isinstance(m.content, str) else json.dumps(m.content) for m in messages)


def _sentences(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        for s in re.split(r"(?<=[.!?])\s+", line):
            s = s.strip()
            if 15 <= len(s) <= 400:
                out.append(s)
    return out


def _evidence(sentence: str) -> str:
    return " ".join(sentence.split()[:30])


def _parse_pages(text: str) -> list[tuple[str, str]]:
    """Find (url, text) blocks written as '=== SOURCE: url ===' or 'URL: url'."""
    pattern = re.compile(r"^(?:=== SOURCE: (\S+) ===|URL: (\S+))$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    pages = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end() : end].split("LINKS ON THIS PAGE:")[0]
        pages.append((m.group(1) or m.group(2), body))
    return pages


def _claim(url: str, sentence: str, value: str) -> dict:
    return {"value": value, "source_url": url, "evidence": _evidence(sentence)}


def build_profile(text: str) -> dict:
    profile: dict[str, Any] = {"founders": [], "investors": [], "notable_customers": [], "deeptech_signals": []}
    seen_founders: set[str] = set()
    for url, body in _parse_pages(text):
        for s in _sentences(body):
            low = s.lower()
            if "one_liner" not in profile and 40 <= len(s) <= 250 and not s.lower().startswith(("title", "cookie")):
                profile["one_liner"] = _claim(url, s, s[:160])
            if re.search(r"fondat|founder|cofondat", low):
                for name in re.findall(NAME, s):
                    if name not in seen_founders and len(profile["founders"]) < 4:
                        seen_founders.add(name)
                        profile["founders"].append(_claim(url, s, name))
            year = re.search(r"(?:fondée|créée|founded|created|née)\D{0,20}((?:19|20)\d\d)", low)
            if year and "founding_year" not in profile:
                profile["founding_year"] = _claim(url, s, year.group(1))
            if re.search(r"lev[ée]e?|raised|series|série|seed|amorçage", low) and re.search(r"m€|million|€|\$", low):
                profile.setdefault("last_funding", _claim(url, s, s[:120]))
            if re.search(r"brevet|patent|phd|doctorat|laboratoire|cnrs|inria|cea\b", low):
                if len(profile["deeptech_signals"]) < 3:
                    profile["deeptech_signals"].append(_claim(url, s, s[:100]))
    return profile


class FakeChatModel(BaseChatModel):
    """Rule-based stand-in for a real model."""

    @property
    def _llm_type(self) -> str:
        return "fake-scout"

    @property
    def _identifying_params(self) -> dict:
        return {"model": "fake"}

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        formatted = [convert_to_openai_tool(t) for t in tools]
        return self.bind(tools=formatted, tool_choice=tool_choice, **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        tools = kwargs.get("tools") or []
        names = [t["function"]["name"] for t in tools]
        if len(names) == 1 and names[0] in STRUCTURED:
            msg = self._structured(names[0], messages)
        elif names:
            msg = self._react(names, messages)
        else:
            msg = AIMessage(content=self._memo(messages))
        out_chars = len(json.dumps(msg.tool_calls)) + len(msg.content)
        in_chars = len(_text(messages))
        msg.usage_metadata = {
            "input_tokens": in_chars // 4, "output_tokens": out_chars // 4,
            "total_tokens": (in_chars + out_chars) // 4,
        }
        return ChatResult(generations=[ChatGeneration(message=msg)])

    # ----- structured answers
    def _structured(self, schema: str, messages: list[BaseMessage]) -> AIMessage:
        text = _text(messages)
        if schema == "LinkSelection":
            args = self._pick_links(text)
        elif schema == "EntityResolution":
            args = self._resolution(text)
        elif schema == "WebProfile":
            args = build_profile(text)
        else:  # SingleAgentAnswer: the agent transcript contains the pages it read
            args = {"resolution": self._resolution(text), "profile": build_profile(text)}
        return AIMessage(content="", tool_calls=[{"name": schema, "args": args, "id": "call_" + uuid.uuid4().hex[:8]}])

    def _pick_links(self, text: str) -> dict:
        k = int(re.search(r"at most (\d+) URLs", text).group(1)) if re.search(r"at most (\d+) URLs", text) else 4
        read_part, _, links_part = text.partition("Links found on the website:")
        already = set(re.findall(r"https?://\S+", read_part))
        links = [u for u in re.findall(r"^- (https?://\S+)", links_part, re.MULTILINE) if u not in already]
        ranked = sorted(links, key=lambda u: next((i for i, w in enumerate(PRIORITY) if w in u.lower()), 99))
        return {"urls": ranked[:k], "reason": "Pages most likely to describe the company, team, funding and legal notice."}

    def _resolution(self, text: str) -> dict:
        registry_results = re.findall(r"RESULT of (?:search_registry|get_company_by_siren):\n(.*?)(?:\n\n(?=AGENT|RESULT|---)|\Z)",
                                      text, re.DOTALL)
        found = re.findall(r"SIREN (\d{9})", "\n".join(registry_results))
        if found:
            return {"siren": found[0], "confidence": "medium", "rationale": "First registry match checked by the agent."}
        return {"siren": None, "confidence": "low", "rationale": "No registry match found."}

    # ----- tool-calling loop (ReAct)
    def _react(self, names: list[str], messages: list[BaseMessage]) -> AIMessage:
        text = _text(messages)
        tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
        calls = {n: sum(1 for m in tool_msgs if m.name == n) for n in names}

        def call(name: str, args: dict) -> AIMessage:
            return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "call_" + uuid.uuid4().hex[:8]}])

        system = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
        if "read_page" in names:  # single-agent baseline
            website = re.search(r"\((https?://[^)]+)\)", system)
            if calls["read_page"] == 0 and website:
                return call("read_page", {"url": website.group(1)})
            if calls["read_page"] < 4:
                read = {m.content.split("\n", 1)[0][5:] for m in tool_msgs if m.name == "read_page"}
                links = re.findall(r"^- (https?://\S+)", tool_msgs[-1].content if tool_msgs else "", re.MULTILINE)
                links = [u for u in re.findall(r"^- (https?://\S+)", text, re.MULTILINE) if u not in read] or links
                ranked = sorted(links, key=lambda u: next((i for i, w in enumerate(PRIORITY) if w in u.lower()), 99))
                if ranked and next((i for i, w in enumerate(PRIORITY) if w in ranked[0].lower()), 99) < 99:
                    return call("read_page", {"url": ranked[0]})
            if calls.get("search_registry", 0) == 0:
                name = re.search(r'startup "([^"]+)"', system)
                return call("search_registry", {"query": name.group(1) if name else "startup"})
            return AIMessage(content="I have read the website and checked the registry.")

        # entity-resolution agent
        if sum(calls.values()) == 0:
            candidates = text.split("found on the website", 1)[-1]
            siren = re.search(r"\b(\d{9})\b", candidates.split("What the website says")[0])
            if siren:
                return call("get_company_by_siren", {"siren": siren.group(1)})
            brand = re.search(r"Startup brand: (.+)", text)
            return call("search_registry", {"query": brand.group(1).strip() if brand else "startup"})
        found = re.findall(r"SIREN (\d{9})", _text(tool_msgs))
        return AIMessage(content=f"I choose SIREN {found[0]}." if found else "I could not identify the company.")

    # ----- memo
    def _memo(self, messages: list[BaseMessage]) -> str:
        text = _text(messages)
        name = re.search(r"## (.+?) — fiche startup", text)
        data_txt = text.split("Verified data (JSON):", 1)[-1].split("\n\nSources:", 1)[0]
        try:
            data = json.loads(data_txt)
        except json.JSONDecodeError:
            data = {}
        prof = data.get("profile") or {}
        reg = data.get("registry") or {}

        def val(key: str) -> str:
            c = prof.get(key)
            return c["value"] if isinstance(c, dict) else "inconnu"

        founders = ", ".join(c["value"] for c in prof.get("founders", [])) or "non trouvés"
        return (
            f"## {name.group(1) if name else 'Startup'} — fiche startup\n"
            f"**En une phrase** : {val('one_liner')}\n\n"
            f"### Produit et marché\n{val('product')}\n\n"
            f"### Équipe\nFondateurs : {founders}\n\n"
            f"### Financement et traction\n{val('last_funding')}\n\n"
            f"### Données légales\n{reg.get('name', 'entité non identifiée')} — SIREN {reg.get('siren', '?')}\n\n"
            f"### Points de vigilance\n(mémo généré par le modèle hors-ligne « fake »)"
        )
