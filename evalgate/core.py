"""Core diffing, regression churn, and rotating holdout logic for evalgate."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class EvalCase:
    case_id: str
    passed: bool
    score: float | None = None
    category: str | None = None
    raw: dict[str, Any] | None = None


def _coerce_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val > 0
    if isinstance(val, str):
        return val.strip().lower() in {"1", "true", "pass", "passed", "ok", "yes"}
    return False


def load_eval_cases(path: str | Path) -> dict[str, EvalCase]:
    """Load eval results from JSON (list or {results/cases: [...]}) or JSONL."""
    p = Path(path)
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        return {}

    records: list[dict[str, Any]]
    if p.suffix.lower() == ".jsonl" or ("\n" in text and not text.startswith("[") and not text.startswith("{")):
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        data = json.loads(text)
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            records = data.get("results") or data.get("cases") or data.get("data") or []
        else:
            raise ValueError(f"Unsupported JSON root type in {path}: {type(data).__name__}")

    cases: dict[str, EvalCase] = {}
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            continue
        cid = str(rec.get("id") or rec.get("case_id") or rec.get("name") or f"case_{idx}")
        if "passed" in rec:
            passed = _coerce_bool(rec["passed"])
        elif "pass" in rec:
            passed = _coerce_bool(rec["pass"])
        elif "status" in rec:
            passed = _coerce_bool(rec["status"])
        elif "score" in rec:
            passed = float(rec["score"]) >= 0.5
        else:
            raise ValueError(f"Record {cid!r} missing 'passed'/'pass'/'status'/'score' field")

        score = float(rec["score"]) if "score" in rec and rec["score"] is not None else None
        category = str(rec["category"]) if rec.get("category") is not None else None
        cases[cid] = EvalCase(case_id=cid, passed=passed, score=score, category=category, raw=rec)
    return cases


def select_holdout_ids(case_ids: list[str], holdout_pct: float, seed: str) -> set[str]:
    """Deterministically select a rotating holdout slice using sha256(seed + ':' + case_id)."""
    if holdout_pct <= 0:
        return set(case_ids)
    if holdout_pct >= 100:
        return set(case_ids)
    scored = []
    for cid in case_ids:
        digest = hashlib.sha256(f"{seed}:{cid}".encode("utf-8")).hexdigest()
        scored.append((digest, cid))
    scored.sort(key=lambda x: x[0])
    k = max(1, round(len(case_ids) * (holdout_pct / 100.0)))
    return {cid for _, cid in scored[:k]}


@dataclass
class DiffReport:
    total_shared: int
    baseline_only: int
    candidate_only: int
    baseline_pass_rate: float
    candidate_pass_rate: float
    accuracy_delta: float
    pass_to_fail: list[str]
    fail_to_pass: list[str]
    pass_to_pass: int
    fail_to_fail: int
    regression_churn_rate: float
    holdout_pct: float | None
    holdout_seed: str | None
    gate_passed: bool
    max_regressions: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def diff_evals(
    baseline: dict[str, EvalCase],
    candidate: dict[str, EvalCase],
    *,
    max_regressions: int = 0,
    holdout_pct: float | None = None,
    holdout_seed: str = "default",
) -> DiffReport:
    shared_ids = sorted(set(baseline.keys()) & set(candidate.keys()))
    baseline_only = len(set(baseline.keys()) - set(candidate.keys()))
    candidate_only = len(set(candidate.keys()) - set(baseline.keys()))

    if holdout_pct is not None and 0 < holdout_pct < 100 and shared_ids:
        selected = select_holdout_ids(shared_ids, holdout_pct, holdout_seed)
        shared_ids = [cid for cid in shared_ids if cid in selected]

    p2f: list[str] = []
    f2p: list[str] = []
    p2p = 0
    f2f = 0

    for cid in shared_ids:
        b = baseline[cid].passed
        c = candidate[cid].passed
        if b and not c:
            p2f.append(cid)
        elif not b and c:
            f2p.append(cid)
        elif b and c:
            p2p += 1
        else:
            f2f += 1

    total = len(shared_ids)
    b_pass = p2p + len(p2f)
    c_pass = p2p + len(f2p)
    b_rate = (b_pass / total) if total else 0.0
    c_rate = (c_pass / total) if total else 0.0
    churn = (len(p2f) / b_pass) if b_pass else 0.0

    return DiffReport(
        total_shared=total,
        baseline_only=baseline_only,
        candidate_only=candidate_only,
        baseline_pass_rate=round(b_rate, 4),
        candidate_pass_rate=round(c_rate, 4),
        accuracy_delta=round(c_rate - b_rate, 4),
        pass_to_fail=p2f,
        fail_to_pass=f2p,
        pass_to_pass=p2p,
        fail_to_fail=f2f,
        regression_churn_rate=round(churn, 4),
        holdout_pct=holdout_pct,
        holdout_seed=holdout_seed if holdout_pct else None,
        gate_passed=len(p2f) <= max_regressions,
        max_regressions=max_regressions,
    )


def format_report(report: DiffReport, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(report.to_dict(), indent=2)
    if fmt == "markdown":
        badge = (
            "![EvalGate](https://img.shields.io/badge/evalgate-PASS-brightgreen)"
            if report.gate_passed
            else "![EvalGate](https://img.shields.io/badge/evalgate-FAIL-red)"
        )
        lines = [
            f"### {badge}",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Shared Cases | {report.total_shared} |",
            f"| Baseline → Candidate | {report.baseline_pass_rate:.1%} → {report.candidate_pass_rate:.1%} ({report.accuracy_delta:+.1%}) |",
            f"| `PASS → FAIL` Regressions | **{len(report.pass_to_fail)}** (max {report.max_regressions}, churn {report.regression_churn_rate:.1%}) |",
            f"| `FAIL → PASS` Fixes | {len(report.fail_to_pass)} |",
        ]
        if report.holdout_pct:
            lines.append(f"| Rotating Holdout | {report.holdout_pct:.0f}% (seed `{report.holdout_seed}`) |")
        if report.pass_to_fail:
            lines.append("")
            lines.append("**Regressed cases:** " + ", ".join(f"`{c}`" for c in report.pass_to_fail[:15]))
        return "\n".join(lines)

    status = "PASS" if report.gate_passed else "FAIL"
    lines = [
        f"evalgate [{status}] | shared={report.total_shared} | "
        f"baseline={report.baseline_pass_rate:.1%} -> candidate={report.candidate_pass_rate:.1%} "
        f"(delta={report.accuracy_delta:+.1%})",
        f"PASS->FAIL regressions: {len(report.pass_to_fail)} (max={report.max_regressions}, "
        f"churn={report.regression_churn_rate:.1%}) | FAIL->PASS fixes: {len(report.fail_to_pass)}",
    ]
    if report.holdout_pct:
        lines.append(f"Rotating holdout: {report.holdout_pct:.0f}% (seed={report.holdout_seed!r})")
    if report.pass_to_fail:
        preview = ", ".join(report.pass_to_fail[:10])
        suffix = f" (+{len(report.pass_to_fail) - 10} more)" if len(report.pass_to_fail) > 10 else ""
        lines.append(f"Regressed cases: {preview}{suffix}")
    return "\n".join(lines)
