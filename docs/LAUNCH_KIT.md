# evalgate — Outer-World Launch Kit

Prepared for external distribution across Hacker News, Reddit (`r/mlops`, `r/LocalLLaMA`), X/Twitter, and Awesome-LLM-Eval directories.

## 1. Show HN
- **Title:** `Show HN: Evalgate – Zero-dep CLI & MCP server to block silent LLM eval PASS→FAIL regressions`
- **URL:** `https://themoonlightlabs.github.io/evalgate/`
- **First Comment:**
  > Aggregate eval accuracy lies: a prompt or model swap can jump from 60% to 80% while silently flipping critical passing cases to FAIL.
  >
  > We built **evalgate** — a zero-dependency Python CLI, GitHub Action, and stdio MCP server that diffs baseline vs. candidate JSONL eval runs, fails CI on per-case `PASS→FAIL` churn (`--max-regressions 0`), and supports commit-seeded rotating holdout slices (`--holdout-pct 20 --seed "$GITHUB_SHA"`) to prevent overfitting to static test sets.
  >
  > Try the zero-signup browser playground or run `pip install git+https://github.com/TheMoonlightLabs/evalgate.git`. Feedback welcome!

## 2. Reddit (`r/mlops` & `r/LocalLLaMA`)
- **Title:** `We built a zero-dependency CLI + MCP server to catch silent PASS→FAIL LLM eval regressions when aggregate accuracy goes up`
- **Body:**
  > Every time we swapped a prompt or model checkpoint, aggregate accuracy looked greener — until users hit regressions on cases that used to pass.
  >
  > **evalgate** (`MIT`, zero external dependencies):
  > - `evalgate diff baseline.jsonl candidate.jsonl --max-regressions 0` (exits 1 on any `PASS→FAIL` flip)
  > - `--holdout-pct 20 --seed "$GITHUB_SHA"` for rotating holdout slices
  > - `evalgate mcp` for stdio JSON-RPC 2.0 integration with Claude Code / Cursor
  > - `evalgate init-action` for drop-in GitHub Actions YAML
  >
  > Live playground: https://themoonlightlabs.github.io/evalgate/
  > Repo: https://github.com/TheMoonlightLabs/evalgate

## 3. X / Twitter Launch Thread (3 posts)
1. Your LLM eval score jumped from 60% to 80%. Congrats — you just shipped 3 silent `PASS→FAIL` regressions. Meet **evalgate**: a zero-dep CLI, GitHub Action & MCP server that blocks per-case regression churn in CI. https://themoonlightlabs.github.io/evalgate/
2. Why aggregate metrics fail in MLOps: teams optimize for headline accuracy and overfit static eval sets. `evalgate` enforces `--max-regressions 0` + commit-seeded rotating holdouts (`--holdout-pct 20 --seed "$GITHUB_SHA"`).
3. Zero dependencies. MIT licensed. Works in GitHub Actions and as a stdio MCP server (`evalgate mcp`). Try the live browser playground or install in 5 seconds: `pip install git+https://github.com/TheMoonlightLabs/evalgate.git`
