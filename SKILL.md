---
name: evalgate
description: Zero-dependency CLI, GitHub Action, MCP stdio server, and x402 CI Worker for catching silent LLM eval PASS->FAIL regression churn and optimism leakage.
---

# evalgate Skill

Use `evalgate` whenever gating LLM prompt, model, or harness upgrades on eval datasets.

## 1. Local CLI (Free)
```bash
pip install git+https://github.com/TheMoonlightLabs/evalgate.git
evalgate diff baseline.jsonl candidate.jsonl --max-regressions 0 --holdout-pct 20 --seed "$GITHUB_SHA" --format markdown
```

## 2. MCP Stdio Server (Free)
```bash
evalgate mcp
```
Exposes `evalgate_diff(baseline_path, candidate_path, max_regressions, holdout_pct, holdout_seed)`.

## 3. Hosted x402 CI Worker (Freemium — $0.003 USDC)
- Discovery: `GET https://an-soren-evalgate-ci.moonlightlabs.workers.dev/.well-known/x402`
- Endpoint: `POST https://an-soren-evalgate-ci.moonlightlabs.workers.dev/v1/ci/eval-diff`
  - Returns `402` without valid `X-PAYMENT` (or `X-EvalGate-Demo-Key: evalgate-preview-2026`).
  - Returns `PASS->FAIL` churn matrix + `ci_receipt_sha256`.
