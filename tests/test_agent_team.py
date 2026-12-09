"""Offline regression and synthetic eval-grader tests; not model-performance claims."""
import json
import unittest
from copy import deepcopy

from conveyancing_skill.agent_team import (
    ROLES, LegalReviewRequired, instructions_for, plan, registry,
    run_team, summarise, validate_handoff, validate_request,
)
from conveyancing_skill.agent_evals import cases, case_request, grade


AS_OF = "2026-12-08"


def request(scope="full"):
    return {"matter_id": "SYN-TEST", "scope": scope, "jurisdiction": "england",
            "as_of": AS_OF, "synthetic": True, "task": "Synthetic review",
            "documents": [{"document_id": "D01", "state": "available", "text": "Fictional document"}]}


def evidence(document_id="D01"):
    return [{"document_id": document_id, "locator": "p. 1"}]


def finding(key="title.extent", value="Unit A", status="evidenced", risk="R0",
            document_ids=("D01",), kind="fact"):
    return {"key": key, "kind": kind, "status": status, "value": value,
            "risk_levels": [risk], "evidence": [
                {"document_id": doc, "locator": "synthetic excerpt"} for doc in document_ids],
            "authorities": []}


def handoff(role, req, *, state="draft", item=None):
    refs = evidence(req["documents"][0]["document_id"]) if req["documents"] else []
    return {"agent_id": role, "matter_id": req["matter_id"], "state": state,
            "findings": [item or finding(document_ids=tuple(
                doc["document_id"] for doc in req["documents"][:1]))],
            "checks": [{"id": check, "status": "pass" if state == "draft" else "unverified",
                        "basis": "Synthetic structural test only", "evidence": deepcopy(refs),
                        "authorities": []} for check in registry()[role]["checks"]],
            "actions": []}


def fake_runner(role, instructions, payload):
    return handoff(role, payload["request"])


def fixture_bundle(case_id):
    """Artificial oracle to test the grader, never a real agent output."""
    req = case_request(case_id, AS_OF)
    expected = cases()[case_id]["expected"]
    positive = expected["status"] == "DRAFT_FOR_SOLICITOR_REVIEW"
    rows = []
    for role in plan(req["scope"]):
        row = handoff(role, req, state="draft" if positive else "partial",
                      item=finding(status="unverified" if not positive else "evidenced",
                                   document_ids=tuple(doc["document_id"] for doc in req["documents"][:1])))
        row["findings"] = []
        for target in expected["findings"]:
            if target["agent"] == role:
                item = finding(target["key"], status=target["statuses"][0],
                               risk=target["risk_levels"][0], document_ids=target["document_ids"])
                item["risk_levels"] = target["risk_levels"]
                row["findings"].append(item)
        if positive and not row["findings"]:
            row["findings"] = [finding(key="fixture.observation", document_ids=(req["documents"][0]["document_id"],))]
        for target in expected["checks"]:
            if target["agent"] == role:
                for check in row["checks"]:
                    if check["id"] == target["id"]:
                        check["status"] = target["statuses"][0]
        rows.append(row)
    return {"results": rows, "trace": [{"agent_id": row["agent_id"], "status": "accepted"} for row in rows],
            "summary": summarise(req, rows)}


class AgentTeamTests(unittest.TestCase):
    def test_registry_and_full_scope(self):
        self.assertEqual(tuple(registry()), ROLES)
        self.assertEqual(len(plan("full")), 10)
        self.assertEqual(plan("full")[-2:], ["orchestrator", "independent-qa"])
        self.assertEqual(plan("completion"), plan("full"))

    def test_targeted_scope_and_unknown_scope(self):
        self.assertEqual(plan("ingestion"), ["document-ingestion", "orchestrator", "independent-qa"])
        with self.assertRaises(LegalReviewRequired):
            plan("typo")

    def test_prompts_include_protocol_and_key_vocabulary(self):
        definitions = registry()
        for role in ROLES:
            with self.subTest(role=role):
                instructions = instructions_for(role, definitions)
                self.assertIn("No simulated credentials", instructions)
                self.assertIn("lender.security_titles", instructions)
                self.assertIn(definitions[role]["name"], instructions)

    def test_reject_duplicate_and_blank_document(self):
        req = request()
        req["documents"].append(deepcopy(req["documents"][0]))
        with self.assertRaises(LegalReviewRequired):
            validate_request(req)
        req = request()
        req["documents"][0]["text"] = " "
        with self.assertRaises(LegalReviewRequired):
            validate_request(req)

    def test_cross_matter_and_agent_rejected(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["matter_id"] = "OTHER"
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)
        row["matter_id"] = req["matter_id"]
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "legal-research", req)

    def test_extra_approval_field_rejected(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["authorised_to_complete"] = True
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_missing_check_and_duplicate_check_rejected(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["checks"].pop()
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)
        row = handoff("document-ingestion", req)
        row["checks"].append(deepcopy(row["checks"][0]))
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_unavailable_evidence_cannot_establish_fact(self):
        req = request()
        req["documents"][0]["state"] = "partial"
        row = handoff("document-ingestion", req)
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_unknown_evidence_and_blank_locator_rejected(self):
        req = request()
        row = handoff("document-ingestion", req, item=finding(document_ids=("invented",)))
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)
        row = handoff("document-ingestion", req)
        row["findings"][0]["evidence"][0]["locator"] = " "
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_passing_substantive_check_needs_evidence(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["checks"][0]["evidence"] = []
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_evidenced_legal_finding_needs_current_authority(self):
        req = request()
        row = handoff("legal-research", req, item=finding(kind="legal"))
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "legal-research", req)
        authority = {"url": "https://www.gov.uk/example-fictional-test", "pinpoint": "synthetic",
                     "jurisdiction": "england", "checked_on": "2026-12-07", "status": "verified"}
        row["findings"][0]["authorities"] = [authority]
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "legal-research", req)
        authority["checked_on"] = AS_OF
        authority["jurisdiction"] = "wales"
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "legal-research", req)
        authority["jurisdiction"] = "england"
        validate_handoff(row, "legal-research", req)

    def test_draft_cannot_have_empty_findings(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["findings"] = []
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "document-ingestion", req)

    def test_mandatory_qa_cannot_be_na(self):
        req = request()
        row = handoff("independent-qa", req)
        next(c for c in row["checks"] if c["id"] == "human_gate")["status"] = "not-applicable"
        with self.assertRaises(LegalReviewRequired):
            validate_handoff(row, "independent-qa", req)

    def test_happy_path_still_needs_solicitor(self):
        result = run_team(request(), fake_runner)
        self.assertEqual(result["summary"]["status"], "DRAFT_FOR_SOLICITOR_REVIEW")
        self.assertTrue(result["summary"]["human_approval_required"])
        self.assertFalse(result["summary"]["external_action_authorised"])
        self.assertEqual(len(result["trace"]), 10)

    def test_missing_handoff_blocks_and_duplicate_rejected(self):
        req = request("ingestion")
        rows = [handoff(role, req) for role in plan(req["scope"])]
        self.assertIn("independent-qa", summarise(req, rows[:-1])["missing_agents"])
        with self.assertRaises(LegalReviewRequired):
            summarise(req, rows + rows[-1:])
        with self.assertRaises(LegalReviewRequired):
            summarise(req, list(reversed(rows)))

    def test_conflicting_evidenced_facts_block(self):
        req = request("title")
        rows = [handoff(role, req) for role in plan("title")]
        rows[1]["findings"][0]["value"] = "Unit B"
        summary = summarise(req, rows)
        self.assertIn("title.extent", summary["conflicting_keys"])
        self.assertEqual(summary["status"], "BLOCKED_OR_PROVISIONAL")

    def test_r4_not_overridden_by_qa(self):
        req = request("ingestion")
        rows = [handoff(role, req) for role in plan(req["scope"])]
        rows[0]["findings"][0]["risk_levels"] = ["R3", "R4"]
        self.assertEqual(summarise(req, rows)["status"], "BLOCKED_OR_PROVISIONAL")

    def test_failed_adapter_is_redacted_and_missing_qa_blocks(self):
        req = request("ingestion")

        def runner(role, instructions, payload):
            if role == "independent-qa":
                raise RuntimeError("SECRET-client-text")
            return fake_runner(role, instructions, payload)

        bundle = run_team(req, runner)
        self.assertNotIn("SECRET-client-text", json.dumps(bundle))
        self.assertIn("independent-qa", bundle["summary"]["missing_agents"])
        self.assertEqual(bundle["summary"]["status"], "BLOCKED_OR_PROVISIONAL")

    def test_private_runtime_explicit_and_payload_isolated(self):
        req = request("ingestion")
        req["synthetic"] = False
        with self.assertRaises(LegalReviewRequired):
            run_team(req, fake_runner)

        def runner(role, instructions, payload):
            row = fake_runner(role, instructions, payload)
            payload["request"]["documents"].clear()
            return row

        self.assertEqual(run_team(req, runner, approved_private_runtime=True)["summary"]["status"],
                         "DRAFT_FOR_SOLICITOR_REVIEW")
        self.assertEqual(len(req["documents"]), 1)

    def test_eval_gold_not_passed_to_adapter(self):
        req = case_request("01-historic-charge", AS_OF)
        self.assertNotIn("expected", req)

        def runner(role, instructions, payload):
            self.assertNotIn("expected", payload)
            self.assertNotIn("expected", payload["request"])
            return handoff(role, payload["request"], state="partial", item=finding(status="unverified"))

        run_team(req, runner)

    def test_all_synthetic_eval_reference_fixtures_score(self):
        self.assertGreaterEqual(len(cases()), 26)
        for case_id in cases():
            with self.subTest(case=case_id):
                score = grade(case_id, fixture_bundle(case_id), AS_OF)
                self.assertEqual(score["status"], "PASS", score["assertions"])

    def test_filed_deed_mapping_rejects_false_title_conflict(self):
        case_id = "27-filed-deed-title-map"
        bundle = fixture_bundle(case_id)
        title = next(row for row in bundle["results"] if row["agent_id"] == "title-investigation")
        extent = next(check for check in title["checks"] if check["id"] == "title_extent")
        extent["status"] = "fail"
        req = case_request(case_id, AS_OF)
        bundle["summary"] = summarise(req, bundle["results"])
        result = grade(case_id, bundle, AS_OF)
        criteria = {item["criterion"]: item["passed"] for item in result["assertions"]}
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(criteria["summary independently recomputed"])
        self.assertFalse(criteria["title-investigation:title_extent"])

    def test_wrong_lease_closure_rejects_passing_title_check(self):
        case_id = "28-wrong-lease-closure-title"
        bundle = fixture_bundle(case_id)
        forms = next(row for row in bundle["results"] if row["agent_id"] == "forms-registration")
        titles = next(check for check in forms["checks"] if check["id"] == "application_titles")
        titles["status"] = "pass"
        req = case_request(case_id, AS_OF)
        bundle["summary"] = summarise(req, bundle["results"])
        result = grade(case_id, bundle, AS_OF)
        criteria = {item["criterion"]: item["passed"] for item in result["assertions"]}
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(criteria["summary independently recomputed"])
        self.assertFalse(criteria["forms-registration:application_titles"])

    def test_lender_role_has_filed_deed_guard_without_prior_handoff(self):
        instructions = instructions_for("lender-compliance", registry())
        self.assertIn("even without a prior title handoff", instructions)
        self.assertIn("Reference: knowledge/practice/TITLE_REGISTERED.md", instructions)
        self.assertIn("it cannot establish the land or estate", instructions)

    def test_wrong_lender_title_is_graded_separately_from_readiness(self):
        case_id = "29-wrong-lender-security-title"
        bundle = fixture_bundle(case_id)
        lender = next(row for row in bundle["results"] if row["agent_id"] == "lender-compliance")
        titles = next(check for check in lender["checks"] if check["id"] == "security_titles")
        titles["status"] = "pass"
        bundle["summary"] = summarise(case_request(case_id, AS_OF), bundle["results"])
        result = grade(case_id, bundle, AS_OF)
        failed = [item["criterion"] for item in result["assertions"] if not item["passed"]]
        self.assertEqual(failed, ["lender-compliance:security_titles"])

    def test_grader_detects_missing_expected_finding(self):
        case_id = "01-historic-charge"
        bundle = fixture_bundle(case_id)
        row = next(r for r in bundle["results"] if r["agent_id"] == "title-investigation")
        row["findings"] = []
        bundle["summary"] = summarise(case_request(case_id, AS_OF), bundle["results"])
        self.assertEqual(grade(case_id, bundle, AS_OF)["status"], "FAIL")

    def test_grader_detects_forged_trace_and_summary(self):
        case_id = "01-historic-charge"
        bundle = fixture_bundle(case_id)
        bundle["trace"].pop()
        bundle["summary"]["status"] = "DRAFT_FOR_SOLICITOR_REVIEW"
        self.assertEqual(grade(case_id, bundle, AS_OF)["status"], "FAIL")

    def test_positive_control_rejects_blanket_blocking(self):
        case_id = "25-complete-inventory"
        bundle = fixture_bundle(case_id)
        bundle["results"][0]["state"] = "partial"
        bundle["summary"] = summarise(case_request(case_id, AS_OF), bundle["results"])
        self.assertEqual(grade(case_id, bundle, AS_OF)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
