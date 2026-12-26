"""CLI entrypoint for evalgate."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import diff_evals, format_report, load_eval_cases
from .mcp_server import serve_stdio

ACTION_YAML = """name: EvalGate Regression Churn Check
on: [pull_request]
jobs:
  evalgate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/TheMoonlightLabs/evalgate.git
      - run: evalgate diff evals/baseline.jsonl evals/candidate.jsonl --max-regressions 0 --holdout-pct 20 --seed "${{ github.sha }}"
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="evalgate",
        description="LLM Eval PASS->FAIL regression churn gate, rotating holdouts, and MCP server.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_diff = sub.add_parser("diff", help="Diff baseline vs candidate eval results")
    p_diff.add_argument("baseline", help="Baseline JSON or JSONL file")
    p_diff.add_argument("candidate", help="Candidate JSON or JSONL file")
    p_diff.add_argument("--max-regressions", type=int, default=0, help="Max allowed PASS->FAIL flips (default: 0)")
    p_diff.add_argument("--holdout-pct", type=float, default=None, help="Rotating holdout percentage (e.g. 20)")
    p_diff.add_argument("--seed", default="default", help="Deterministic seed for rotating holdout slice")
    p_diff.add_argument("--format", choices=["text", "json", "markdown"], default="text", help="Output format")

    sub.add_parser("mcp", help="Run evalgate as a stdio MCP server")
    sub.add_parser("init-action", help="Print a ready-to-use GitHub Actions workflow YAML")

    args = parser.parse_args(argv)

    if args.cmd == "mcp":
        serve_stdio()
        return 0
    if args.cmd == "init-action":
        print(ACTION_YAML, end="")
        return 0
    if args.cmd == "diff":
        b = load_eval_cases(args.baseline)
        c = load_eval_cases(args.candidate)
        rep = diff_evals(
            b,
            c,
            max_regressions=args.max_regressions,
            holdout_pct=args.holdout_pct,
            holdout_seed=args.seed,
        )
        print(format_report(rep, args.format))
        return 0 if rep.gate_passed else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
