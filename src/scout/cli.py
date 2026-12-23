"""Command line: `uv run scout <command>`.

  scout research "Pasqal" https://www.pasqal.com          research one startup
  scout label                                            label the evaluation set (SIRENs, founders)
  scout eval --mode multi --model gemma-4-31b-it        evaluate a strategy on data/startups.csv
  scout compare runs/A runs/B                            compare evaluation runs
  scout models                                           list the available models
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .config import DEFAULT_MODEL, MODELS, Budget


def _utf8_console() -> None:
    # Windows terminals sometimes default to an old encoding: force UTF-8 for accents.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "startup"


def cmd_research(args) -> None:
    from .research import STEP_LABELS, research

    print(f"Researching {args.name} ({args.website}) with {args.model}, mode {args.mode}...")
    result = research(
        args.name, args.website, model=args.model, mode=args.mode, use_cache=not args.no_cache,
        budget=Budget(max_pages=args.max_pages),
        on_step=lambda node, out: print(f"  done: {STEP_LABELS.get(node, node)}"),
    )
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / f"{slug(args.name)}_{args.mode}_{slug(args.model)}"
    base.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    base.with_suffix(".md").write_text(result["memo"] or "(no memo)", encoding="utf-8")

    print("\n" + (result["memo"] or "(no memo)"))
    print("\nChecks:")
    for check in result["checks"]:
        print(f"  [{check['level']}] {check['message']}")
    s = result["stats"]
    print(f"\n{s['api_calls']} API call(s) ({s['cache_hits']} from cache), "
          f"{s['input_tokens']} tokens in / {s['output_tokens']} out, {s['seconds']}s")
    if result["error"]:
        print(f"\nERROR: {result['error']}")
        print("\n".join(result["log"][-3:]))
    print(f"\nSaved: {base.with_suffix('.md')} and {base.with_suffix('.json')}")


def cmd_label(args) -> None:
    from .evaluate import label_interactively

    label_interactively(Path(args.startups), Path(args.labels))


def cmd_eval(args) -> None:
    from .evaluate import load_startups, run_eval

    startups = load_startups(Path(args.startups), Path(args.labels))
    if args.only:
        wanted = {n.strip().lower() for n in args.only.split(",")}
        startups = [s for s in startups if s.name.lower() in wanted]
    if args.limit:
        startups = startups[: args.limit]
    print(f"Evaluating {len(startups)} startups, mode {args.mode}, model {args.model}")
    out_dir, summary = run_eval(startups, args.model, args.mode, Path(args.out),
                                use_cache=not args.no_cache, budget=Budget(max_pages=args.max_pages))
    print("\n" + (out_dir / "report.md").read_text(encoding="utf-8").split("## Per company")[0])
    print(f"Full report: {out_dir / 'report.md'}")


def cmd_compare(args) -> None:
    from .evaluate import compare

    dirs = [Path(d) for d in args.runs] or sorted(p for p in Path("runs").iterdir() if p.is_dir())
    table = compare(dirs)
    print(table)
    Path("runs").mkdir(exist_ok=True)
    Path("runs/comparison.md").write_text("# Comparison of evaluation runs\n\n" + table + "\n", encoding="utf-8")
    print("\nSaved: runs/comparison.md")


def cmd_models(args) -> None:
    for name, spec in MODELS.items():
        price = "n/a" if spec.price_in is None else f"${spec.price_in}/${spec.price_out} per 1M tokens"
        print(f"{name:24} {spec.provider:8} {price:30} {spec.note}")


def main(argv: list[str] | None = None) -> None:
    _utf8_console()
    parser = argparse.ArgumentParser(prog="scout", description="Startup research agents.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, eval_cmd=False):
        p.add_argument("--model", default=DEFAULT_MODEL, help=f"model name (default {DEFAULT_MODEL}; 'fake' = offline)")
        p.add_argument("--mode", default="multi", choices=["multi", "single"])
        p.add_argument("--no-cache", action="store_true", help="always call the model (for timing measurements)")
        p.add_argument("--max-pages", type=int, default=Budget.max_pages)
        if eval_cmd:
            p.add_argument("--startups", default="data/startups.csv")
            p.add_argument("--labels", default="data/labels.csv")
            p.add_argument("--limit", type=int, default=0, help="only the first N startups")
            p.add_argument("--only", default="", help="comma-separated names")
            p.add_argument("--out", default="runs")

    p = sub.add_parser("research", help="research one startup")
    p.add_argument("name")
    p.add_argument("website")
    p.add_argument("--out", default="results")
    common(p)
    p.set_defaults(func=cmd_research)

    p = sub.add_parser("label", help="label the evaluation set")
    p.add_argument("--startups", default="data/startups.csv")
    p.add_argument("--labels", default="data/labels.csv")
    p.set_defaults(func=cmd_label)

    p = sub.add_parser("eval", help="evaluate a strategy on many startups")
    common(p, eval_cmd=True)
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("compare", help="compare evaluation runs")
    p.add_argument("runs", nargs="*", help="run folders (default: all folders in runs/)")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("models", help="list available models")
    p.set_defaults(func=cmd_models)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
