"""Evaluation on the fake website: metrics, report and comparison."""

import json

from scout.evaluate import Startup, compare, run_eval, score

from .conftest import GOOD_SIREN, SITE


def test_score_founders_and_entity():
    result = {
        "resolution": {"siren": GOOD_SIREN, "confidence": "high"},
        "grounding": {"claims": 4, "grounded": 3, "rate": 0.75},
        "profile": {"founders": [{"value": "Claire Martin"}, {"value": "Bob Nobody"}]},
        "stats": {"api_calls": 5},
    }
    m = score(result, Startup("Quantix", SITE, GOOD_SIREN, ["Claire Martin", "Paul Dubois"]), None)
    assert m["entity_correct"] is True
    assert m["founders_precision"] == 0.5 and m["founders_recall"] == 0.5
    assert m["ungrounded_claims"] == 1


def test_eval_and_compare(fetcher, tmp_path):
    startups = [Startup("Quantix", SITE, GOOD_SIREN, ["Claire Martin", "Paul Dubois"])]
    out_multi, summary_multi = run_eval(startups, "fake", "multi", tmp_path, fetcher=fetcher, progress=lambda *_: None)
    out_single, summary_single = run_eval(startups, "fake", "single", tmp_path, fetcher=fetcher,
                                          progress=lambda *_: None)

    assert summary_multi["entity_accuracy"] == 1.0
    assert summary_multi["founders_recall"] == 1.0
    assert summary_multi["founding_year_ok"] == 1.0
    # The rule-based fake single agent picks the first registry hit (a closed company): the eval sees it.
    assert summary_single["entity_accuracy"] == 0.0
    report = (out_single / "report.md").read_text(encoding="utf-8")
    assert "wrong entity" in report

    assert json.loads((out_multi / "summary.json").read_text())["mode"] == "multi"
    table = compare([out_multi, out_single])
    assert table.count("| fake |") == 2


def test_csv_saved_by_french_excel(tmp_path):
    from scout.evaluate import read_csv

    path = tmp_path / "startups.csv"
    path.write_bytes("name;website\r\nSociété Générale Tech;https://example.fr\r\n".encode("cp1252"))
    assert read_csv(path) == [{"name": "Société Générale Tech", "website": "https://example.fr"}]
