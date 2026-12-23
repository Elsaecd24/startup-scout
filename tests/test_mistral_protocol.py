"""Runs the real Mistral integration against a simulated Mistral API.

This checks, without any API key or network, that the requests we send respect Mistral's
rules (message order, tool-call ids) and that its answers are understood, including a
"429 too many requests" answer that must be retried.
"""

import json
import re

import httpx
import pytest

import scout.llm as llm_module
import scout.research as research_module
from scout.config import Budget

from .conftest import SITE

SCHEMA_ANSWERS = {
    "LinkSelection": lambda text: {"urls": re.findall(r"^- (https?://\S+)", text.split("Links found")[-1], re.M)[:3],
                                   "reason": "useful pages"},
    "EntityResolution": lambda text: {"siren": "912345675", "confidence": "high", "rationale": "legal notice"},
    "WebProfile": lambda text: {"founding_year": {"value": "2021", "source_url": SITE + "/a-propos",
                                                  "evidence": "Quantix a été fondée en 2021 par Claire Martin"},
                                "founders": []},
}
SCHEMA_ANSWERS["SingleAgentAnswer"] = lambda text: {"resolution": SCHEMA_ANSWERS["EntityResolution"](text),
                                                    "profile": SCHEMA_ANSWERS["WebProfile"](text)}


class FakeMistralAPI:
    def __init__(self):
        self.requests = []
        self.rate_limited_once = False

    def check_rules(self, body: dict) -> None:
        messages = body["messages"]
        assert messages[-1]["role"] in ("user", "tool"), "Mistral refuses a conversation ending with the assistant"
        pending = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                assert not pending
                pending = [c["id"] for c in m["tool_calls"]]
                assert all(re.fullmatch(r"[A-Za-z0-9]{9}", i) for i in pending), "tool call ids: 9 alphanumeric chars"
            elif m["role"] == "tool":
                assert m["tool_call_id"] in pending
                pending.remove(m["tool_call_id"])
            else:
                assert not pending, "every tool call must be answered before the next message"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        if not self.rate_limited_once:
            self.rate_limited_once = True
            return httpx.Response(429, json={"message": "Requests rate limit exceeded"})
        self.check_rules(body)
        text = "\n".join(str(m.get("content")) for m in body["messages"])
        tools = [t["function"]["name"] for t in body.get("tools") or []]
        message = {"role": "assistant", "content": ""}
        if body.get("tool_choice") == "any" and len(tools) == 1:  # structured output
            args = SCHEMA_ANSWERS[tools[0]](text)
            message["tool_calls"] = [{"id": "abcDEF123", "type": "function",
                                      "function": {"name": tools[0], "arguments": json.dumps(args)}}]
        elif tools and body["messages"][-1]["role"] == "user":  # agent loop: first call a tool
            message["tool_calls"] = [{"id": "xyzXYZ789", "type": "function",
                                      "function": {"name": "get_company_by_siren",
                                                   "arguments": json.dumps({"siren": "912345675"})}}]
        else:
            message["content"] = "## Quantix — fiche startup\nMémo de test [1]."
        return httpx.Response(200, json={
            "id": "cmpl", "object": "chat.completion", "model": body["model"],
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if message.get("tool_calls") else "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        })


@pytest.fixture
def mistral(monkeypatch):
    api = FakeMistralAPI()
    real_make_llm = llm_module.make_llm

    def make_llm(name, **kwargs):
        model = real_make_llm(name, **kwargs)
        model.client = httpx.Client(base_url="https://api.mistral.ai/v1", transport=httpx.MockTransport(api))
        return model

    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    monkeypatch.setattr(research_module, "make_llm", make_llm)
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: None)  # no real waiting in tests
    return api


def test_multi_agent_with_simulated_mistral(fetcher, mistral):
    result = research_module.research("Quantix", SITE, model="mistral-small-latest", fetcher=fetcher,
                                      budget=Budget(max_pages=5))
    assert result["error"] is None, result["log"]
    assert result["resolution"]["siren"] == "912345675"
    assert result["registry"]["name"] == "QUANTIX"
    assert result["profile"]["founding_year"]["value"] == "2021"
    assert result["memo"].startswith("## Quantix")
    assert result["stats"]["input_tokens"] >= 100
    assert len(mistral.requests) >= 5


def test_single_agent_with_simulated_mistral(fetcher, mistral):
    result = research_module.research("Quantix", SITE, model="mistral-small-latest", mode="single",
                                      fetcher=fetcher, budget=Budget(max_pages=5))
    assert result["error"] is None, result["log"]
    assert result["resolution"]["siren"] == "912345675"
