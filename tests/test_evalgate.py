import json
import tempfile
import unittest
from pathlib import Path

from evalgate.cli import main
from evalgate.core import diff_evals, load_eval_cases
from evalgate.mcp_server import handle_rpc


class TestEvalGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.base_path = self.root / "baseline.jsonl"
        self.cand_path = self.root / "candidate.jsonl"

        base_rows = [
            {"id": "c1", "passed": True},
            {"id": "c2", "passed": True},
            {"id": "c3", "passed": False},
            {"id": "c4", "passed": False},
            {"id": "c5", "passed": True},
        ]
        # Aggregate accuracy goes UP (60% -> 80%), yet c1 regresses PASS -> FAIL!
        cand_rows = [
            {"id": "c1", "passed": False},
            {"id": "c2", "passed": True},
            {"id": "c3", "passed": True},
            {"id": "c4", "passed": True},
            {"id": "c5", "passed": True},
        ]
        self.base_path.write_text("\n".join(json.dumps(r) for r in base_rows) + "\n")
        self.cand_path.write_text("\n".join(json.dumps(r) for r in cand_rows) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_detects_pass_to_fail_even_when_accuracy_increases(self):
        b = load_eval_cases(self.base_path)
        c = load_eval_cases(self.cand_path)
        rep = diff_evals(b, c, max_regressions=0)
        self.assertGreater(rep.accuracy_delta, 0)
        self.assertEqual(rep.pass_to_fail, ["c1"])
        self.assertEqual(rep.fail_to_pass, ["c3", "c4"])
        self.assertFalse(rep.gate_passed)

    def test_rotating_holdout_is_deterministic_per_seed(self):
        b = load_eval_cases(self.base_path)
        c = load_eval_cases(self.cand_path)
        r1 = diff_evals(b, c, holdout_pct=40, holdout_seed="release-v1")
        r2 = diff_evals(b, c, holdout_pct=40, holdout_seed="release-v1")
        self.assertEqual(r1.total_shared, 2)
        self.assertEqual(r1.pass_to_fail, r2.pass_to_fail)

    def test_cli_exit_code_and_json_output(self):
        rc_fail = main(["diff", str(self.base_path), str(self.cand_path), "--format", "json"])
        self.assertEqual(rc_fail, 1)
        rc_pass = main(["diff", str(self.base_path), str(self.cand_path), "--max-regressions", "1", "--format", "markdown"])
        self.assertEqual(rc_pass, 0)

    def test_mcp_server_initialize_list_and_call(self):
        init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "evalgate")

        listed = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(listed["result"]["tools"][0]["name"], "evalgate_diff")

        called = handle_rpc({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "evalgate_diff",
                "arguments": {
                    "baseline_path": str(self.base_path),
                    "candidate_path": str(self.cand_path),
                    "max_regressions": 0,
                },
            },
        })
        self.assertTrue(called["result"]["isError"])
        payload = json.loads(called["result"]["content"][0]["text"])
        self.assertEqual(payload["pass_to_fail"], ["c1"])


if __name__ == "__main__":
    unittest.main()
