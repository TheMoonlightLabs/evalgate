"""Zero-dependency MCP (Model Context Protocol) stdio server for evalgate."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .core import diff_evals, format_report, load_eval_cases


TOOLS = [
    {
        "name": "evalgate_diff",
        "description": (
            "Diff baseline vs candidate LLM eval JSON/JSONL files, detect PASS->FAIL "
            "regression churn, and optionally enforce a deterministic rotating holdout slice."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "baseline_path": {"type": "string", "description": "Path to baseline eval JSON/JSONL"},
                "candidate_path": {"type": "string", "description": "Path to candidate eval JSON/JSONL"},
                "max_regressions": {"type": "integer", "default": 0},
                "holdout_pct": {"type": "number", "description": "Optional rotating holdout % (e.g. 20)"},
                "holdout_seed": {"type": "string", "default": "default"},
            },
            "required": ["baseline_path", "candidate_path"],
        },
    }
]


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "evalgate", "version": __version__},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "evalgate_diff":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        try:
            b = load_eval_cases(args["baseline_path"])
            c = load_eval_cases(args["candidate_path"])
            rep = diff_evals(
                b,
                c,
                max_regressions=int(args.get("max_regressions", 0)),
                holdout_pct=args.get("holdout_pct"),
                holdout_seed=str(args.get("holdout_seed", "default")),
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": format_report(rep, "json")}],
                    "isError": not rep.gate_passed,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True},
            }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = handle_rpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
