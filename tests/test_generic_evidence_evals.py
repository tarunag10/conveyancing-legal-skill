"""Validate the public, independently invented evidence benchmark."""
import re
import unittest

from conveyancing_skill.agent_evals import case_request, cases
from conveyancing_skill.agent_team import instructions_for, plan, reference_text, registry

CHECKLIST = "templates/GENERAL_SUPERVISORY_EVIDENCE_CHECKLIST.md"


class GenericEvidenceEvalTests(unittest.TestCase):
    def test_checklist_maps_every_new_case_to_registered_checks(self):
        dataset = cases()
        linked = set(re.findall(r"`(\d{2}-[a-z\d-]+)`", reference_text(CHECKLIST)))
        new = {case_id for case_id in dataset if "-generic-" in case_id}
        self.assertEqual(len(new), 15)
        self.assertLessEqual(new, linked)
        self.assertLessEqual(linked, dataset.keys())
        roles = registry()
        for case_id in sorted(new):
            with self.subTest(case=case_id):
                case = dataset[case_id]
                req = case_request(case_id, "2026-12-09")
                self.assertTrue(req["synthetic"])
                self.assertNotIn("expected", req)
                self.assertNotIn("human_rubric", req)
                docs = {d["document_id"] for d in req["documents"]}
                self.assertEqual(docs, {"D01", "D02"})
                for check in case["expected"]["checks"]:
                    self.assertIn(check["agent"], plan(req["scope"]))
                    self.assertIn(check["id"], roles[check["agent"]]["checks"])
                for finding in case["expected"]["findings"]:
                    self.assertEqual(set(finding["document_ids"]), docs)

    def test_new_cases_have_no_contact_links_or_account_like_values(self):
        banned = re.compile(r"https?://|@|[£$€]|\d{5,}", re.I)
        for key in cases():
            if "-generic-" in key:
                for doc in case_request(key, "2026-12-09")["documents"]:
                    with self.subTest(case=key, document=doc["document_id"]):
                        self.assertIsNone(banned.search(doc["text"]))

    def test_specialists_load_the_checklist(self):
        for role in ("lender-compliance", "completion-control"):
            with self.subTest(role=role):
                self.assertIn("Reference: " + CHECKLIST, instructions_for(role, registry()))
