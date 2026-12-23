"""Evaluation: run a strategy on many startups and measure it.

Metrics (per company, then averaged):
- entity_correct      : did the agent find the right SIREN? (needs your labels)
- grounding_rate      : share of claims whose evidence sentence is really on the website
                        (no labels needed: this measures invented facts)
- ungrounded_claims   : number of claims removed by the verifier
- founders P / R      : founders found vs your labels (precision / recall)
- founding_year_ok    : website founding year within 1 year of the registry creation date
- coverage            : share of profile fields filled with a verified fact
- cost                : model calls, tokens, seconds, estimated $ at paid list prices
"""

from __future__ import annotations

import csv
import json
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz

from .config import Budget, get_model_spec
from .fetch import Fetcher
from .registry import RegistryRecord, get_by_siren, search_registry
from .research import research
from .schemas import PROFILE_FIELDS


@dataclass
class Startup:
    name: str
    website: str
    siren: str = ""  # verified by a human
    founders: list[str] | None = None  # verified by a human


def read_csv(path: Path) -> list[dict]:
    """Read a CSV, also when it was saved by Excel (French Excel uses ';' and an old encoding)."""
    if not path.exists():
        return []
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    first_line = text.splitlines()[0] if text else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    rows = csv.DictReader(text.splitlines(), delimiter=delimiter)
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in rows if any(row.values())]


def load_startups(startups_csv: Path, labels_csv: Path) -> list[Startup]:
    labels = {row["name"].strip(): row for row in read_csv(labels_csv)}
    out = []
    for row in read_csv(startups_csv):
        name = row["name"].strip()
        label = labels.get(name, {})
        founders = [f.strip() for f in (label.get("founders") or "").split(";") if f.strip()]
        out.append(Startup(name, row["website"].strip(), (label.get("siren") or "").strip(), founders or None))
    return out


# ------------------------------------------------------------------ labeling helper
def label_interactively(startups_csv: Path, labels_csv: Path, fetcher: Fetcher | None = None) -> None:
    """Ask you, company by company, which registry entry is the right one. Saves data/labels.csv."""
    fetcher = fetcher or Fetcher()
    existing = {row["name"]: row for row in read_csv(labels_csv)}
    rows = list(existing.values())
    print("For each startup, pick the right legal entity. Tip: check the website's legal notice")
    print("(mentions légales) or https://annuaire-entreprises.data.gouv.fr if unsure.\n")
    for row in read_csv(startups_csv):
        name = row["name"].strip()
        if name in existing:
            continue
        print(f"=== {name}  ({row['website']})")
        candidates = search_registry(fetcher, name, limit=5)
        if not candidates:
            print("  (registry unreachable or no match: type the SIREN from the website's legal notice)")
        for i, r in enumerate(candidates, 1):
            print(f"  {i}. {r.summary()}")
        answer = input("  Number, a 9-digit SIREN, Enter to skip, q to quit: ").strip().lower()
        if answer == "q":
            break
        siren, record = "", None
        if answer.isdigit() and len(answer) <= 2 and 1 <= int(answer) <= len(candidates):
            record = candidates[int(answer) - 1]
        elif re.fullmatch(r"\d{9}", answer.replace(" ", "")):
            siren = answer.replace(" ", "")  # kept even if the registry is unreachable right now
            record = get_by_siren(fetcher, siren)
        if record:
            siren = record.siren
            people = [o.name for o in record.officers if not o.is_company]
            print(f"  Officers in the registry: {', '.join(people) or 'none'}")
        founders = input("  Founders' full names separated by ';' (Enter = leave empty): ").strip()
        rows.append({"name": name, "website": row["website"], "siren": siren, "founders": founders, "notes": ""})
        _write_labels(labels_csv, rows)
        print("  saved.\n")
    print(f"Labels saved in {labels_csv}")


def _write_labels(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "website", "siren", "founders", "notes"])
        writer.writeheader()
        writer.writerows(rows)


# ------------------------------------------------------------------ metrics
def _same_person(a: str, b: str) -> bool:
    return fuzz.token_set_ratio(a.lower(), b.lower()) >= 85


def score(result: dict, startup: Startup, truth: RegistryRecord | None) -> dict:
    stats = result.get("stats", {})
    pred_siren = (result.get("resolution") or {}).get("siren")
    pred_siren = re.sub(r"\D", "", pred_siren) if pred_siren else None
    grounding = result.get("grounding") or {}
    profile = result.get("profile") or {}
    m = {
        "name": startup.name,
        "error": result.get("error"),
        "pages_read": len(result.get("pages", [])),
        "predicted_siren": pred_siren,
        "true_siren": startup.siren or None,
        "entity_correct": (pred_siren == startup.siren) if startup.siren else None,
        "confidence": (result.get("resolution") or {}).get("confidence"),
        "claims": grounding.get("claims", 0),
        "grounded": grounding.get("grounded", 0),
        "ungrounded_claims": grounding.get("claims", 0) - grounding.get("grounded", 0),
        "grounding_rate": grounding.get("rate"),
        "coverage": round(sum(1 for f in PROFILE_FIELDS if profile.get(f)) / len(PROFILE_FIELDS), 3),
    }
    found = [c["value"] for c in profile.get("founders") or []]
    if startup.founders:
        hits_p = sum(any(_same_person(f, t) for t in startup.founders) for f in found)
        hits_r = sum(any(_same_person(t, f) for f in found) for t in startup.founders)
        m["founders_precision"] = round(hits_p / len(found), 3) if found else None
        m["founders_recall"] = round(hits_r / len(startup.founders), 3)
    year = (profile.get("founding_year") or {}).get("value", "")
    match = re.search(r"(19|20)\d\d", year or "")
    if match and truth and truth.creation_date:
        m["founding_year_ok"] = abs(int(match.group(0)) - int(truth.creation_date[:4])) <= 1
    for key in ("api_calls", "llm_calls", "input_tokens", "output_tokens", "seconds", "estimated_cost_usd", "retries"):
        m[key] = stats.get(key)
    return m


def _mean(values) -> float | None:
    values = [float(v) for v in values if v is not None]
    return round(statistics.mean(values), 3) if values else None


def summarize(metrics: list[dict], mode: str, model: str) -> dict:
    claims = sum(m["claims"] for m in metrics)
    grounded = sum(m["grounded"] for m in metrics)
    costs = [m["estimated_cost_usd"] for m in metrics if m["estimated_cost_usd"] is not None]
    return {
        "mode": mode,
        "model": model,
        "companies": len(metrics),
        "errors": sum(1 for m in metrics if m["error"]),
        "labeled_companies": sum(1 for m in metrics if m["entity_correct"] is not None),
        "entity_accuracy": _mean(m["entity_correct"] for m in metrics),
        "grounding_rate": round(grounded / claims, 3) if claims else None,
        "ungrounded_per_company": _mean(m["ungrounded_claims"] for m in metrics),
        "founders_precision": _mean(m.get("founders_precision") for m in metrics),
        "founders_recall": _mean(m.get("founders_recall") for m in metrics),
        "founding_year_ok": _mean(m.get("founding_year_ok") for m in metrics),
        "coverage": _mean(m["coverage"] for m in metrics),
        "api_calls_per_company": _mean(m["api_calls"] for m in metrics),
        "input_tokens_per_company": _mean(m["input_tokens"] for m in metrics),
        "output_tokens_per_company": _mean(m["output_tokens"] for m in metrics),
        "seconds_per_company": _mean(m["seconds"] for m in metrics),
        "est_cost_usd_per_company": _mean(costs) if costs else None,
    }


def _pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.0f}%"


def _num(x, digits: int = 1) -> str:
    return "n/a" if x is None else f"{x:.{digits}f}"


def write_report(out_dir: Path, summary: dict, metrics: list[dict], results: list[dict]) -> Path:
    s = summary
    cost = s["est_cost_usd_per_company"]
    cost_txt = "n/a" if cost is None else f"${cost:.4f}"
    lines = [
        f"# Evaluation — mode `{s['mode']}`, model `{s['model']}`",
        "",
        f"{s['companies']} companies, {s['errors']} error(s), {s['labeled_companies']} with a human-verified SIREN.",
        "",
        "| Metric | Value |", "|---|---|",
        f"| Right legal entity (SIREN) | {_pct(s['entity_accuracy'])} |",
        f"| Claims backed by a real sentence (grounding) | {_pct(s['grounding_rate'])} |",
        f"| Unsupported claims removed per company | {_num(s['ungrounded_per_company'])} |",
        f"| Founders precision / recall | {_pct(s['founders_precision'])} / {_pct(s['founders_recall'])} |",
        f"| Founding year consistent with registry | {_pct(s['founding_year_ok'])} |",
        f"| Profile coverage | {_pct(s['coverage'])} |",
        f"| Model API calls per company | {_num(s['api_calls_per_company'])} |",
        f"| Tokens per company (in / out) | {_num(s['input_tokens_per_company'], 0)} / {_num(s['output_tokens_per_company'], 0)} |",
        f"| Seconds per company | {_num(s['seconds_per_company'])} |",
        f"| Estimated cost per company at paid prices | {cost_txt} |",
        "",
        "## Per company", "",
        "| Startup | SIREN found | Right? | Grounded claims | Coverage | API calls | Seconds |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in metrics:
        right = {True: "yes", False: "**NO**", None: "-"}[m["entity_correct"]]
        lines.append(f"| {m['name']} | {m['predicted_siren'] or '-'} | {right} | {m['grounded']}/{m['claims']} | "
                     f"{_pct(m['coverage'])} | {m['api_calls']} | {m['seconds']} |")
    lines += ["", "## Error analysis (look at these first)", ""]
    for m, r in zip(metrics, results, strict=True):
        problems = []
        if r.get("error"):
            problems.append(f"- crashed: `{r['error']}`")
        if m["entity_correct"] is False:
            problems.append(f"- wrong entity: chose {m['predicted_siren']} instead of {m['true_siren']} "
                            f"— rationale: {(r.get('resolution') or {}).get('rationale', '')}")
        for field, value in (r.get("annotated_profile") or {}).items():
            for claim in value if isinstance(value, list) else [value]:
                if claim and not claim.get("grounded", True):
                    problems.append(f"- unsupported `{field}` = \"{claim['value']}\" "
                                    f"(evidence: \"{claim['evidence'][:120]}\")")
        if m["pages_read"] <= 1:
            problems.append(f"- only {m['pages_read']} page(s) read (site blocked, JavaScript-only or down?)")
        if problems:
            lines += [f"**{m['name']}**", *problems, ""]
    path = out_dir / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_eval(startups: list[Startup], model: str, mode: str, out_root: Path = Path("runs"),
             use_cache: bool = True, budget: Budget | None = None, fetcher: Fetcher | None = None,
             progress=print) -> tuple[Path, dict]:
    get_model_spec(model)  # fail fast on a typo
    fetcher = fetcher or Fetcher()
    run_id = time.strftime("%Y%m%d-%H%M%S") + f"_{mode}_{model.replace(':', '-').replace('/', '-')}"
    out_dir = out_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics, results = [], []
    with (out_dir / "results.jsonl").open("w", encoding="utf-8") as raw:
        for i, startup in enumerate(startups, 1):
            progress(f"[{i}/{len(startups)}] {startup.name} ...")
            result = research(startup.name, startup.website, model=model, mode=mode,
                              budget=budget, use_cache=use_cache, fetcher=fetcher)
            truth = get_by_siren(fetcher, startup.siren) if startup.siren else None
            m = score(result, startup, truth)
            metrics.append(m)
            results.append(result)
            raw.write(json.dumps(result, ensure_ascii=False) + "\n")
            raw.flush()
            right = {True: "right entity", False: "WRONG entity", None: "unlabeled"}[m["entity_correct"]]
            progress(f"      SIREN {m['predicted_siren']} ({right}), {m['grounded']}/{m['claims']} grounded, "
                     f"{m['api_calls']} API calls, {m['seconds']}s" + (f", ERROR {m['error']}" if m["error"] else ""))
    summary = summarize(metrics, mode, model)
    with (out_dir / "metrics.csv").open("w", encoding="utf-8", newline="") as f:
        keys = list(dict.fromkeys(k for m in metrics for k in m))  # all columns, in order of appearance
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(metrics)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_report(out_dir, summary, metrics, results)
    return out_dir, summary


def compare(run_dirs: list[Path]) -> str:
    """Markdown table comparing several evaluation runs (e.g. multi vs single, big vs small model)."""
    rows = []
    for d in run_dirs:
        path = d / "summary.json"
        if path.exists():
            rows.append(json.loads(path.read_text(encoding="utf-8")))
    if not rows:
        return "No summary.json found in the given folders."
    lines = [
        "| Mode | Model | Companies | Right entity | Grounding | Unsupported/company | Coverage | API calls | Tokens in/out | Seconds | Est. $/company |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in rows:
        cost = "n/a" if s["est_cost_usd_per_company"] is None else f"{s['est_cost_usd_per_company']:.4f}"
        lines.append(
            f"| {s['mode']} | {s['model']} | {s['companies']} | {_pct(s['entity_accuracy'])} | "
            f"{_pct(s['grounding_rate'])} | {_num(s['ungrounded_per_company'])} | {_pct(s['coverage'])} | "
            f"{_num(s['api_calls_per_company'])} | {_num(s['input_tokens_per_company'], 0)}/"
            f"{_num(s['output_tokens_per_company'], 0)} | {_num(s['seconds_per_company'])} | {cost} |"
        )
    return "\n".join(lines)
