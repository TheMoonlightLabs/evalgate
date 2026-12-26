# evalgate

Zero-dependency **CLI**, **GitHub Action**, and **MCP stdio server** for catching silent LLM eval `PASS -> FAIL` regression churn and optimism leakage.

## Why?
Teams gating LLM upgrades on fixed 200–500 case golden eval sets hit two silent failures:
1. **Aggregate accuracy masks regressions:** overall pass rate goes up while previously passing cases quietly flip `PASS -> FAIL`.
2. **Optimism leakage:** reusing the exact same fixed eval set across releases overfits prompts/models to the gate.

`evalgate` fails CI when `PASS -> FAIL` flips exceed `--max-regressions` and supports deterministic rotating holdout slices (`--holdout-pct 20 --seed "$GITHUB_SHA"`).

## Install & Quickstart

```bash
pip install git+https://github.com/TheMoonlightLabs/evalgate.git

# Gate a candidate eval run against baseline (exits 1 on any PASS->FAIL flip)
evalgate diff baseline.jsonl candidate.jsonl --max-regressions 0

# Enforce a rotating 20% holdout slice seeded by release/commit SHA
evalgate diff baseline.jsonl candidate.jsonl --holdout-pct 20 --seed v1.4.0 --format json

# Print ready-to-use GitHub Actions workflow
evalgate init-action > .github/workflows/evalgate.yml
```

## MCP Server Mode
Run `evalgate mcp` as a zero-dependency stdio MCP server exposing `evalgate_diff` for Claude Code, Cursor, Codex, or Pi.
