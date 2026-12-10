import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bridge", HERE / "leanconvey_bridge.py")
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.data = bridge.read_json(HERE / "examples/two-titles.json")

    def test_missing_title(self):
        self.assertEqual(bridge.validate(self.data)[-1], "missing")
        with patch.object(bridge.subprocess, "run", return_value=CompletedProcess([], 0, "blocked\n", "")):
            result = bridge.verify(self.data, Path("trusted-binary"))
        self.assertEqual(result["status"], "model_agreement")
        self.assertFalse(result["completion_authorised"])
        self.assertTrue(result["human_review_required"])

    def test_invalid_inputs(self):
        for titles, evidence in [([], {}), (["A", "A"], {"A": "confirmed"}), (["A", "B"], {"A": "confirmed"}), (["A"], {"A": "confirmed", "B": "confirmed"})]:
            with self.subTest(titles=titles, evidence=evidence):
                self.data["required_titles"], self.data["title_evidence"] = titles, evidence
                with self.assertRaises(ValueError):
                    bridge.validate(self.data)

    def test_unknown_and_contradictory(self):
        for status in ("unknown", "contradictory"):
            self.data["priority"] = status
            with patch.object(bridge.subprocess, "run", return_value=CompletedProcess([], 0, "conditions_satisfied", "")):
                result = bridge.verify(self.data, Path("trusted-binary"))
            self.assertEqual(result["status"], "mismatch")

    def test_missing_binary(self):
        with patch.object(bridge.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(bridge.verify(self.data, Path("missing"))["status"], "unavailable")

    def test_inventory_drift_and_new_rule(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "knowledge/legislation"
            directory.mkdir(parents=True)
            path = directory / "rules.json"
            path.write_text(json.dumps([{"id": "a", "text": "changed"}, {"id": "new"}]))
            mapping = root / "mapping.json"
            mapping.write_text(json.dumps({"mappings": [{"rule_id": "a", "baseline": {"id": "a", "text": "old"}}, {"rule_id": "removed", "baseline": {"id": "removed"}}]}))
            report = bridge.inventory(root, mapping)
            self.assertEqual(report["counts"], {"not_formalised": 1, "removed_source_rule": 1, "stale_candidate": 1})
            self.assertEqual(report["legally_verified_count"], 0)

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=bridge.unique_pairs)

    @unittest.skipUnless(os.environ.get("LEANCONVEY_REAL_BINARY"), "requires built Lean executable")
    def test_real_binary(self):
        binary = Path(os.environ["LEANCONVEY_REAL_BINARY"])
        for status in ("missing", "unknown", "contradictory", "confirmed"):
            self.data["title_evidence"]["SYNTH-B"] = status
            result = bridge.verify(self.data, binary)
            self.assertEqual(result["status"], "model_agreement")
            self.assertEqual(result["lean_outcome"], "conditions_satisfied" if status == "confirmed" else "blocked")
            self.assertFalse(result["completion_authorised"])


if __name__ == "__main__":
    unittest.main()
