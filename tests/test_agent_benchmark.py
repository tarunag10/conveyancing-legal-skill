"""Synthetic transport and runner regressions, with no network calls."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from conveyancing_skill.agent_benchmark import execute, main, score, test_double as conservative_mock
from conveyancing_skill.agent_evals import case_request, cases
from conveyancing_skill.agent_team import plan
from conveyancing_skill.benchmark_providers import RestCandidate, decode_json
from test_agent_team import fixture_bundle

AS_OF = "2026-12-08"
ADVERSE = "02-two-security-titles"
POSITIVE = "25-complete-inventory"


class BenchmarkTests(unittest.TestCase):
    def test_answer_isolation_and_call_counts(self):
        gold = cases()

        def candidate(instructions, payload, schema, call):
            sent = json.dumps([instructions, payload, schema])
            self.assertNotIn("Synthetic eval coverage", sent)
            self.assertNotIn("cases.json", sent)
            self.assertNotIn("human_rubric", sent)
            for case_id in gold:
                self.assertNotIn(case_id, sent)
            self.assertTrue(payload["request"]["matter_id"].startswith("SYN-"))
            return conservative_mock(instructions, payload, schema, call)

        req = case_request(ADVERSE, AS_OF)
        for config, count in (("single", 1), ("supervised", len(plan(req["scope"])))):
            with self.subTest(config=config):
                bundle, calls, _ = execute(req, config, candidate, None)
                result = score(ADVERSE, bundle, AS_OF, gold[ADVERSE]["expected"])
                self.assertEqual(len(calls), count)
                self.assertTrue(result["complete"], bundle["trace"])
                self.assertEqual(result["critical_flags"], ["lender-compliance:lender.security_titles"])
                self.assertEqual(result["evidence"], {"required": 2, "cited": 0, "quote_anchored": 0})

    def test_positive_control_and_validated_two_title_oracle(self):
        for case_id in (ADVERSE, POSITIVE):
            # Reference-guided fixtures are confined to this assertion test.
            fixture = fixture_bundle(case_id)
            by_role = {row["agent_id"]: row for row in fixture["results"]}

            def oracle(_instructions, payload, _schema, _call):
                rows = [{**by_role[role], "matter_id": payload["request"]["matter_id"]}
                        for role in payload["role_checks"]]
                return {"handoffs": rows} if payload["configuration"] == "single" else rows[0]

            for config in ("single", "supervised"):
                with self.subTest(case_id=case_id, config=config):
                    bundle, _, _ = execute(case_request(case_id, AS_OF), config, oracle, None)
                    result = score(case_id, bundle, AS_OF, cases()[case_id]["expected"])
                    self.assertEqual(result["status"], "PASS")
                    self.assertFalse(result["critical_flags"])
                    self.assertGreater(result["evidence"]["quote_anchored"], 0)
                    self.assertFalse(result["false_positive_blocker"])

    def test_invalid_single_output_is_incomplete_not_false_positive(self):
        req = case_request(POSITIVE, AS_OF)
        bundle, calls, _ = execute(req, "single", lambda *_: {"handoffs": [{"agent_id": "bogus"}]}, None)
        result = score(POSITIVE, bundle, AS_OF, cases()[POSITIVE]["expected"])
        self.assertEqual(len(calls), 1)
        self.assertFalse(result["complete"])
        self.assertTrue(result["positive_control_blocked"])
        self.assertFalse(result["false_positive_blocker"])

    def test_cli_default_mock_and_reject_unapproved_live(self):
        with tempfile.TemporaryDirectory() as directory, patch(
                "conveyancing_skill.benchmark_providers.post_json", side_effect=AssertionError):
            output = Path(directory) / "run"
            args = ["--case", POSITIVE, "--as-of", AS_OF, "--repeats", "2", "--output", str(output)]
            with self.assertRaises(SystemExit):
                main(args + ["--provider", "openai", "--model", "gpt-5.4-mini"])
            self.assertFalse(output.exists())
            self.assertEqual(main(args), 0)
            self.assertEqual(len((output / "trials.jsonl").read_text().splitlines()), 4)
            self.assertIn("Mock execution only", (output / "report.md").read_text())
            review = (output / "review.jsonl").read_text()
            self.assertNotIn(POSITIVE, review)
            self.assertNotIn("configuration", review)


class ProviderTests(unittest.TestCase):
    def test_mock_wire_contracts_and_usage(self):
        expected = {"input": 80, "cached_input": 20, "cache_write": 0, "output": 30}
        schema = {"type": "object", "additionalProperties": False, "properties": {}, "required": []}
        for provider in ("openai", "anthropic", "gemini"):
            def transport(url, headers, body, timeout):
                self.assertEqual(timeout, 22)
                self.assertNotIn("tools", body)
                self.assertNotIn("?", url)
                if provider == "openai":
                    self.assertEqual(url, "https://api.openai.com/v1/responses")
                    self.assertFalse(body["store"])
                    self.assertTrue(body["text"]["format"]["strict"])
                    self.assertEqual(body["text"]["format"]["schema"], schema)
                    return {"status": "completed", "model": "resolved", "output": [
                        {"type": "reasoning"},
                        {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}],
                            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 20},
                                      "output_tokens": 30}}
                if provider == "anthropic":
                    self.assertEqual(headers["anthropic-version"], "2023-06-01")
                    self.assertEqual(body["output_config"]["format"]["schema"], schema)
                    return {"stop_reason": "end_turn", "model": "resolved",
                            "content": [{"type": "text", "text": "{}"}],
                            "usage": {"input_tokens": 80, "cache_read_input_tokens": 20, "output_tokens": 30}}
                self.assertEqual(headers["x-goog-api-key"], "mock-credential")
                self.assertEqual(body["generationConfig"]["responseJsonSchema"], schema)
                return {"modelVersion": "resolved", "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"thought": True}, {"text": "{}"}]}}],
                        "usageMetadata": {"promptTokenCount": 100, "cachedContentTokenCount": 20,
                                          "candidatesTokenCount": 10, "thoughtsTokenCount": 20,
                                          "totalTokenCount": 130}}

            with self.subTest(provider=provider):
                call = {}
                self.assertEqual(RestCandidate(provider, "test-model", 555, 22, transport=transport)(
                    "Instructions", {"request": {}}, schema, call), {})
                self.assertEqual(call["usage"], expected)
                self.assertEqual(call["returned_model"], "resolved")

    def test_refused_and_truncated_responses(self):
        bad = {
            "openai": {"status": "completed", "output": [
                {"type": "message", "content": [{"type": "refusal", "refusal": "No"}]}]},
            "anthropic": {"stop_reason": "max_tokens"},
            "gemini": {"candidates": [{"finishReason": "MAX_TOKENS"}]},
        }
        for provider, raw in bad.items():
            with self.subTest(provider=provider), self.assertRaises(ValueError):
                RestCandidate(provider, "model", 500, 10, transport=lambda *_: raw)(
                    "instructions", {}, {}, {})
        with self.assertRaises(ValueError):
            decode_json('{"agent_id":"x","agent_id":"y"}')
        with self.assertRaises(ValueError):
            RestCandidate("openai", "model", 500, 10)
