"""Offline regression and synthetic eval-grader tests; not model-performance claims."""
import json
import unittest
from copy import deepcopy

from conveyancing_skill.agent_team import (
    ROLES, LegalReviewRequired, instructions_for, plan, reference_text, registry,
    run_team, summarise, validate_handoff, validate_request,
)
from conveyancing_skill.agent_evals import cases, case_request, grade


AS_OF = "2026-12-08"


def request(scope="full"):
    return {"matter_id": "SYN-TEST", "scope": scope, "jurisdiction": "england",
            "as_of": AS_OF, "synthetic": True, "task": "Synthetic review",
            "documents": [{"document_id": "D01", "state": "available", "text": "Fictional document"}]}


def evidence(req, *document_ids):
    docs = {doc["document_id"]: doc for doc in req["documents"]}
    return [{"document_id": doc_id,
             "locator": "quote:" + docs[doc_id]["text"][:100] if doc_id in docs
             and docs[doc_id]["text"].strip() else "document"} for doc_id in document_ids]


def finding(key="title.extent", value="Unit A", status="evidenced", risk="R0",
            document_ids=("D01",), kind="fact"):
    return {"key": key, "kind": kind, "status": status, "value": value,
            "risk_levels": [risk], "evidence": [
                {"document_id": doc, "locator": "quote:Fictional document"} for doc in document_ids],
            "authorities": []}


def handoff(role, req, *, state="draft", item=None):
    refs = evidence(req, req["documents"][0]["document_id"]) if req["documents"] else []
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
                item["evidence"] = evidence(req, *target["document_ids"])
                row["findings"].append(item)
        if positive and not row["findings"]:
            row["findings"] = [finding(key="fixture.observation", document_ids=(req["documents"][0]["document_id"],))]
            row["findings"][0]["evidence"] = evidence(req, req["documents"][0]["document_id"])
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
                self.assertIn("Reference: SKILL.md\n", instructions)
                self.assertIn("Mandatory operating protocol", instructions)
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
        row = handoff("document-ingestion", req, state="partial")
        with self.assertRaisesRegex(LegalReviewRequired, "Evidenced finding requires available document"):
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
        summary = summarise(req, rows[:-1])
        self.assertIn("independent-qa", summary["missing_agents"])
        self.assertIn("independent-qa: missing handoff", summary["blockers"])
        self.assertEqual(summary["status"], "BLOCKED_OR_PROVISIONAL")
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
        self.assertEqual(bundle["trace"][-1]["failure_code"], "adapter_error")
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

        with self.assertRaises(LegalReviewRequired):
            run_team(req, runner, approved_private_runtime=True)
        private_scopes = {role: {"task": "Scoped fictional review", "document_ids": ["D01"],
                                 "prior_handoff_ids": []} for role in plan(req["scope"])}
        self.assertEqual(run_team(req, runner, approved_private_runtime=True,
                                  private_scopes=private_scopes)["summary"]["status"],
                         "DRAFT_FOR_SOLICITOR_REVIEW")
        self.assertEqual(len(req["documents"]), 1)

    def test_eval_gold_not_passed_to_adapter(self):
        req = case_request("01-historic-charge", AS_OF)
        observed = []

        def runner(role, instructions, payload):
            observed.append((instructions, deepcopy(payload)))
            return handoff(role, payload["request"], state="partial", item=finding(
                status="unverified", document_ids=()))

        run_team(req, runner)
        self.assertEqual(len(observed), len(plan(req["scope"])))
        expected = cases()["01-historic-charge"]
        for instructions, payload in observed:
            self.assertEqual(set(payload), {"request", "prior_handoffs", "prior_failed_agents"})
            self.assertEqual(payload["request"], req)
            raw = instructions + json.dumps(payload)
            for leak in ("knowledge/agents/evals/cases.json", expected["human_rubric"],
                         json.dumps(expected["expected"])):
                self.assertNotIn(leak, raw)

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

    def test_grader_detects_forged_summary_without_trace_failure(self):
        case_id = "01-historic-charge"
        bundle = fixture_bundle(case_id)
        bundle["summary"]["status"] = "DRAFT_FOR_SOLICITOR_REVIEW"
        result = grade(case_id, bundle, AS_OF)
        self.assertEqual([x["criterion"] for x in result["assertions"] if not x["passed"]],
                         ["summary independently recomputed"])

    def test_grader_detects_missing_trace_without_forged_summary(self):
        case_id = "01-historic-charge"
        bundle = fixture_bundle(case_id)
        bundle["trace"].pop()
        result = grade(case_id, bundle, AS_OF)
        self.assertEqual([x["criterion"] for x in result["assertions"] if not x["passed"]],
                         ["planned routing and trace sequence", "all mandatory handoffs observed"])

    def test_invented_quote_rejected_without_other_failed_fields(self):
        req = request()
        row = handoff("document-ingestion", req)
        row["findings"][0]["evidence"][0]["locator"] = "quote:An absent fictional passage"
        with self.assertRaisesRegex(LegalReviewRequired, "Evidence quote not present"):
            validate_handoff(row, "document-ingestion", req)

    def test_authority_does_not_replace_matter_evidence(self):
        req = request()
        row = handoff("document-ingestion", req)
        check = row["checks"][0]
        check["evidence"] = []
        check["authorities"] = [{"url": "https://example.org/fictional", "pinpoint": "section",
                                 "jurisdiction": "england", "checked_on": AS_OF, "status": "verified"}]
        with self.assertRaisesRegex(LegalReviewRequired, "Passing check needs available matter evidence"):
            validate_handoff(row, "document-ingestion", req)

    def test_missing_risk_and_low_risk_not_established(self):
        req = request("ingestion")
        rows = [handoff(role, req) for role in plan(req["scope"])]
        item = rows[0]["findings"][0]
        item["status"] = "unverified"
        item["risk_levels"] = []
        with self.assertRaisesRegex(LegalReviewRequired, "risk classification"):
            summarise(req, rows)
        item["risk_levels"] = ["R0"]
        self.assertEqual(summarise(req, rows)["status"], "BLOCKED_OR_PROVISIONAL")

    def test_unsupported_inapplicability_prevents_ready_draft(self):
        req = request("ingestion")
        rows = [handoff(role, req) for role in plan(req["scope"])]
        rows[0]["checks"][0]["status"] = "not-applicable"
        self.assertEqual(summarise(req, rows)["status"], "BLOCKED_OR_PROVISIONAL")

    def test_native_claude_agents_are_read_only_without_discovery_or_web(self):
        for role in ROLES:
            with self.subTest(role=role):
                config = reference_text(f".claude/agents/conveyancing-{role}.md")
                self.assertEqual([line for line in config.splitlines() if line.startswith("tools:")],
                                 ["tools: Read"])
                self.assertIn("only use fictional evidence", config)

    def test_schema_expresses_structural_filters(self):
        request_schema = json.loads(reference_text("schemas/agent-request.schema.json"))
        handoff_schema = json.loads(reference_text("schemas/agent-handoff.schema.json"))
        request_doc = request_schema["properties"]["documents"]["items"]["properties"]
        self.assertEqual(request_doc["document_id"]["pattern"],
                         request_schema["properties"]["matter_id"]["pattern"])
        self.assertEqual(set(handoff_schema["properties"]["agent_id"]["enum"]), set(ROLES))
        fields = handoff_schema["properties"]["findings"]["items"]["properties"]
        self.assertEqual(fields["risk_levels"]["minItems"], 1)
        self.assertIn("quote:", fields["evidence"]["items"]["properties"]["locator"]["pattern"])

    def test_future_as_of_rejected(self):
        req = request()
        req["as_of"] = "2099-01-01"
        with self.assertRaisesRegex(LegalReviewRequired, "Future as-of"):
            validate_request(req)

    def test_original_request_is_frozen_during_adapter_calls(self):
        req = request("ingestion")
        observed = []

        def runner(role, instructions, payload):
            observed.append(payload["request"]["documents"][0]["text"])
            req["documents"][0]["text"] = "Changed outside the call"
            return fake_runner(role, instructions, payload)

        result = run_team(req, runner)
        self.assertEqual(observed, ["Fictional document"] * 3)
        self.assertEqual(result["summary"]["status"], "DRAFT_FOR_SOLICITOR_REVIEW")

    def test_private_role_minimisation_and_unapproved_handoff_rejected(self):
        req = request("title")
        req["synthetic"] = False
        req["documents"].append({"document_id": "D02", "text": "Second fixture", "state": "available"})
        scopes = {role: {"task": "Sanitised scope", "document_ids": ["D01"],
                         "prior_handoff_ids": []} for role in plan(req["scope"])}
        scopes["document-ingestion"]["document_ids"] = ["D01", "D02"]
        scopes["title-investigation"]["prior_handoff_ids"] = ["document-ingestion"]
        scopes["legal-research"]["document_ids"] = []
        with self.assertRaisesRegex(LegalReviewRequired, "handoff exceeds"):
            run_team(req, fake_runner, private_scopes=scopes, approved_private_runtime=True)
        scopes["title-investigation"]["prior_handoff_ids"] = []
        calls = {}

        def adapter(role, instructions, payload):
            calls[role] = payload
            if role == "legal-research":
                bundle = handoff(role, payload["request"], state="partial")
                bundle["findings"] = []
                return bundle
            return fake_runner(role, instructions, payload)

        run_team(req, adapter, private_scopes=scopes, approved_private_runtime=True)
        assert set(calls) == set(plan(req["scope"]))
        self.assertEqual(calls["legal-research"]["request"]["documents"], [])
        self.assertEqual(calls["legal-research"]["prior_handoffs"], [])
        self.assertEqual([d["document_id"] for d in calls["title-investigation"]["request"]["documents"]], ["D01"])
        self.assertNotIn("Second fixture", json.dumps(calls["title-investigation"]))

    def test_input_budget_and_invalid_output_have_safe_trace_reasons(self):
        req = request("ingestion")

        def must_not_run(*args):
            self.fail("Runner must not be invoked for oversized input")

        blocked = run_team(req, must_not_run, context_budget_chars=1)
        self.assertEqual({x.get("failure_code") for x in blocked["trace"]}, {"input_budget"})

        def invalid(*args):
            return {"junk": "secret diagnostic details"}

        blocked = run_team(req, invalid)
        self.assertEqual({x.get("failure_code") for x in blocked["trace"]}, {"invalid_handoff"})
        self.assertNotIn("secret diagnostic details", json.dumps(blocked))

    def test_positive_control_rejects_blanket_blocking(self):
        case_id = "25-complete-inventory"
        bundle = fixture_bundle(case_id)
        bundle["results"][0]["state"] = "partial"
        bundle["summary"] = summarise(case_request(case_id, AS_OF), bundle["results"])
        self.assertEqual(grade(case_id, bundle, AS_OF)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
