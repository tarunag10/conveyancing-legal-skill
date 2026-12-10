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
        self.assertEqual(args[0], ["./formal/.lake/build/bin/leanconvey", "check-stdin"])
        self.assertEqual(kwargs["cwd"], bridge.ROOT)
        self.assertEqual(kwargs["input"], "confirmed confirmed confirmed confirmed confirmed missing\n")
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
            supplement = root / "knowledge/building-safety"
            directory.mkdir(parents=True)
            supplement.mkdir()
            authority = {"id": "s", "text": "original", "monitor": True}
            original = {"id": "a", "source_id": "s", "text": "old", "approved": False}
            rule_path = directory / "rules.json"
            source_path = directory / "source-index.json"
            extra_rule = {"id": "supplement", "source_id": "supp"}
            extra_source = {"id": "supp"}
            rule_path.write_text(json.dumps([original, {"id": "new"}]))
            source_path.write_text(json.dumps([authority]))
            (supplement / "rules.json").write_text(json.dumps([extra_rule]))
            (supplement / "sources.json").write_text(json.dumps([extra_source]))
            mapping = root / "mapping.json"
            mapping.write_text(json.dumps({"mappings": [{"rule_id": "a", "baseline": original, "source_baseline": authority}, {"rule_id": "removed", "baseline": {"id": "removed", "source_id": "s"}, "source_baseline": authority}]}))
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps({"rule_ids": ["a", "removed", "supplement"], "files": {}}))
            def scan():
                return bridge.inventory(root, mapping, baseline)
            def status(report):
                return {e["rule_id"]: e["status"] for e in report["entries"]}
            report = scan()
            self.assertEqual(status(report), {"a": "candidate_not_legally_reviewed", "new": "new_unformalised", "removed": "removed_source_rule", "supplement": "not_formalised"})
            self.assertEqual(report["source_rule_count"], 3)
            self.assertEqual(report["source_authority_count"], 2)
            self.assertEqual(report["legally_verified_count"], 0)
            self.assertTrue(bridge.has_drift(report))
            self.assertIn({"path": "knowledge/building-safety/rules.json", "status": "added"}, report["changed_paths_since_baseline"])
            for changed in (dict(authority, text="changed"), dict(authority, monitor=1)):
                source_path.write_text(json.dumps([changed]))
                self.assertEqual(status(scan())["a"], "stale_candidate")
            source_path.write_text("[]")
            self.assertEqual(status(scan())["a"], "stale_candidate")
            source_path.write_text(json.dumps([authority]))
            for changed in (dict(original, text="changed"), dict(original, approved=0)):
                rule_path.write_text(json.dumps([changed]))
                self.assertEqual(status(scan())["a"], "stale_candidate")
            source_path.write_text(json.dumps([authority, authority]))
            with self.assertRaises(ValueError):
                scan()
            source_path.write_text(json.dumps([authority, extra_source]))
            with self.assertRaises(ValueError):
                scan()

    def test_checked_in_baseline_and_broader_drift(self):
        report = bridge.inventory()
        # Verify supplement is present and persisted baseline has matching paths.
        self.assertIn("r-bsa-building", {e["rule_id"] for e in report["entries"]})
        self.assertGreater(report["source_rule_count"], 40)
        self.assertIn("knowledge/building-safety/rules.json", report["knowledge_manifest"])
        baseline = bridge.read_json(HERE / "knowledge-baseline.json")
        self.assertIn("SKILL.md", baseline["files"])
        # Technical snapshot can legitimately drift as the main plugin grows.
        self.assertEqual(bridge.has_drift(report), bool(report["changed_paths_since_baseline"] or any(report["counts"].get(s, 0) for s in ("new_unformalised", "stale_candidate", "removed_source_rule"))))

    def test_strict_drift_independent_signals(self):
        clean = {"counts": {"not_formalised": 56}, "changed_paths_since_baseline": []}
        self.assertFalse(bridge.has_drift(clean))
        for state in ("new_unformalised", "stale_candidate", "removed_source_rule"):
            self.assertTrue(bridge.has_drift({"counts": {state: 1}, "changed_paths_since_baseline": []}))
        self.assertTrue(bridge.has_drift({"counts": {}, "changed_paths_since_baseline": [{"path": "SKILL.md", "status": "modified"}]}))

    def test_duplicate_json_key_via_file_reader(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate.json"
            for text in ('{"a": 1, "a": 2}', '{"title_evidence":{"A":"missing","A":"confirmed"}}'):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    bridge.read_json(path)

    def test_specialised_schema_requires_exact_title_set(self):
        schema = bridge.schema_for_titles(["A", "B"])
        self.assertEqual(schema["properties"]["required_titles"]["const"], ["A", "B"])
        title = schema["properties"]["title_evidence"]
        self.assertEqual(title["required"], ["A", "B"])
        self.assertEqual(set(title["properties"]), {"A", "B"})
        self.assertFalse(title["additionalProperties"])
        with self.assertRaises(ValueError):
            bridge.schema_for_titles(["A", "A"])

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
