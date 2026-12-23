"""End-to-end tests: both strategies on the fake website, with the offline fake model."""

from scout.config import Budget
from scout.research import research

from .conftest import GOOD_SIREN, SITE


def run(fetcher, mode):
    steps = []
    result = research("Quantix", SITE, model="fake", mode=mode, fetcher=fetcher,
                      budget=Budget(max_pages=6), on_step=lambda node, out: steps.append(node))
    assert result["error"] is None, result["log"]
    return result, steps


def test_multi_agent_end_to_end(fetcher):
    result, steps = run(fetcher, "multi")
    assert steps[0] == "web_researcher"
    assert set(steps[1:3]) == {"entity_resolver", "profile_extractor"}  # parallel branches
    assert steps[-2:] == ["verifier", "memo_writer"]

    urls = [p["url"] for p in result["pages"]]
    assert any("mentions-legales" in u for u in urls), "legal notice must always be read"
    assert not any("login" in u for u in urls), "robots.txt forbids /login"
    assert result["siren_candidates"][0]["siren"] == GOOD_SIREN
    assert result["resolution"]["siren"] == GOOD_SIREN
    assert result["registry"]["name"] == "QUANTIX"
    assert result["github"]["total_stars"] == 120

    profile = result["profile"]
    assert {c["value"] for c in profile["founders"]} >= {"Claire Martin", "Paul Dubois"}
    assert profile["founding_year"]["value"] == "2021"
    assert result["grounding"]["claims"] > 0
    assert result["grounding"]["rate"] == 1.0
    assert any(c["level"] == "ok" and "officers" in c["message"] for c in result["checks"])
    assert "Sources" in result["memo"] and "annuaire-entreprises" in result["memo"]

    stats = result["stats"]
    assert stats["llm_calls"] >= 4 and stats["input_tokens"] > 0


def test_single_agent_end_to_end(fetcher):
    result, steps = run(fetcher, "single")
    assert steps == ["single_agent", "verifier", "memo_writer"]
    assert result["resolution"]["siren"] is not None
    assert result["registry"] is not None
    assert result["pages"], "the single agent must have read pages"
    assert result["stats"]["llm_calls"] >= 3


def test_second_run_uses_cache(fetcher):
    first, _ = run(fetcher, "multi")
    second, _ = run(fetcher, "multi")
    assert second["stats"]["cache_hits"] == second["stats"]["llm_calls"]
    assert second["resolution"] == first["resolution"]


def test_unreachable_website_does_not_crash(fetcher):
    result = research("Nowhere", "https://www.does-not-exist.example", model="fake", fetcher=fetcher)
    assert result["error"] is None
    assert any(c["level"] == "alert" for c in result["checks"])
