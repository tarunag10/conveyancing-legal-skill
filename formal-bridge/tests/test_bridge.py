import copy
import importlib.util
import itertools
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bridge", HERE / "leanconvey_bridge.py")
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.data = bridge.read_json(HERE / "examples/two-titles.json")

    def assert_no_approval(self, result):
        self.assertFalse(result["completion_authorised"])
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["legal_interpretation_verified"])

    def test_missing_title_and_fixed_executable(self):
        with patch.object(bridge.subprocess, "run", return_value=CompletedProcess([], 0, "blocked\n", "")) as run:
            result = bridge.verify(self.data)
        self.assertEqual(result["status"], "model_agreement")
        self.assertEqual(result["lean_outcome"], "blocked")
        self.assert_no_approval(result)
        args, kwargs = run.call_args
        self.assertEqual(args[0], [str(bridge.BINARY), "check", "confirmed", "confirmed", "confirmed", "confirmed", "confirmed", "missing"])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["timeout"], 15)

    def test_invalid_inputs_never_execute(self):
        variants = []
        for titles, evidence in [([], {}), (["A", "A"], {"A": "confirmed"}), (["A", "B"], {"A": "confirmed"}), (["A"], {"A": "confirmed", "B": "confirmed"}), (["A\n"], {"A\n": "confirmed"}), (["A"], {"A": []}), ([{}], {})]:
            variants.append(dict(self.data, required_titles=titles, title_evidence=evidence))
        for status in ([], {}, None, "confirmed; echo bad", "--help", "not_applicable"):
            variants.append(dict(self.data, priority=status))
        variants.extend([dict(self.data, binary="/tmp/other"), dict(self.data, schema_version=True), dict(self.data, schema_version=1.0)])
        for data in variants:
            with self.subTest(data=data), patch.object(bridge.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    bridge.verify(data)
                run.assert_not_called()

    def test_mismatch_both_directions(self):
        for title_status, observed in (("unknown", "conditions_satisfied"), ("contradictory", "conditions_satisfied"), ("confirmed", "blocked")):
            self.data["title_evidence"]["SYNTH-B"] = title_status
            with patch.object(bridge.subprocess, "run", return_value=CompletedProcess([], 0, observed, "")):
                result = bridge.verify(self.data)
            self.assertEqual(result["status"], "mismatch")
            self.assert_no_approval(result)

    def test_missing_binary_timeout_and_invalid_encoding(self):
        for error, status in [(FileNotFoundError(), "unavailable"), (TimeoutExpired("check", 15), "unavailable"), (UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"), "runtime_error")]:
            with self.subTest(error=error), patch.object(bridge.subprocess, "run", side_effect=error):
                result = bridge.verify(self.data)
                self.assertEqual(result["status"], status)
                self.assert_no_approval(result)

    def test_untrusted_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "leanconvey"
            binary.symlink_to(Path(folder) / "other")
            with patch.object(bridge, "BINARY", binary), patch.object(bridge.subprocess, "run") as run:
                self.assertEqual(bridge.verify(self.data)["status"], "unavailable")
                run.assert_not_called()

    def test_nonzero_and_unexpected_stdout(self):
        for code, output in [(1, "blocked"), (0, "unexpected"), (0, "blocked\nconditions_satisfied")]:
            with patch.object(bridge.subprocess, "run", return_value=CompletedProcess([], code, output, "")):
                result = bridge.verify(self.data)
            self.assertEqual(result["status"], "runtime_error")
            self.assert_no_approval(result)

    def test_inventory_drift_and_new_rule(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "knowledge/legislation"
            directory.mkdir(parents=True)
            authority = {"id": "s", "text": "original"}
            original = {"id": "a", "source_id": "s", "text": "old"}
            rule_path = directory / "rules.json"
            source_path = directory / "source-index.json"
            rule_path.write_text(json.dumps([original, {"id": "new"}]))
            source_path.write_text(json.dumps([authority]))
            mapping = root / "mapping.json"
            mapping.write_text(json.dumps({"mappings": [{"rule_id": "a", "baseline": original, "source_baseline": authority}, {"rule_id": "removed", "baseline": {"id": "removed", "source_id": "s"}, "source_baseline": authority}]}))
            report = bridge.inventory(root, mapping)
            self.assertEqual(report["counts"], {"candidate_not_legally_reviewed": 1, "not_formalised": 1, "removed_source_rule": 1})
            self.assertEqual(report["legally_verified_count"], 0)
            source_path.write_text(json.dumps([dict(authority, text="changed")]))
            self.assertEqual(bridge.inventory(root, mapping)["counts"]["stale_candidate"], 1)
            source_path.write_text("[]")
            self.assertEqual(bridge.inventory(root, mapping)["counts"]["stale_candidate"], 1)
            source_path.write_text(json.dumps([authority]))
            rule_path.write_text(json.dumps([dict(original, text="changed")]))
            self.assertEqual(bridge.inventory(root, mapping)["counts"]["stale_candidate"], 1)
            source_path.write_text(json.dumps([authority, authority]))
            with self.assertRaises(ValueError):
                bridge.inventory(root, mapping)

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=bridge.unique_pairs)

    @unittest.skipUnless(os.environ.get("LEANCONVEY_REQUIRE_REAL_BINARY") == "1", "requires built Lean executable")
    def test_real_binary(self):
        self.assertTrue(bridge.BINARY.is_file())
        positive = copy.deepcopy(self.data)
        positive["title_evidence"]["SYNTH-B"] = "confirmed"
        cases = [positive]
        for gate in bridge.GATES:
            for state in ("missing", "unknown", "contradictory"):
                cases.append(dict(positive, **{gate: state}))
        for a, b in itertools.product(sorted(bridge.STATUSES), repeat=2):
            cases.append(dict(positive, title_evidence={"SYNTH-A": a, "SYNTH-B": b}))
        for data in cases:
            with self.subTest(data=data):
                result = bridge.verify(data)
                expected = "conditions_satisfied" if all(x == "confirmed" for x in bridge.validate(data)) else "blocked"
                self.assertEqual(result["status"], "model_agreement")
                self.assertEqual(result["lean_outcome"], expected)
                self.assert_no_approval(result)


if __name__ == "__main__":
    unittest.main()
