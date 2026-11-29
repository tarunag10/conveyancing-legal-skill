"""Offline regression checks for Handbook scope and lender checklist coverage."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LenderInstructionReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = json.loads((ROOT / "knowledge/legislation/rules.json").read_text(encoding="utf-8"))
        cls.rule = next(row for row in cls.rules if row["id"] == "r-lender-parts")
        cls.source_index = json.loads((ROOT / "knowledge/legislation/source-index.json").read_text(encoding="utf-8"))
        cls.source = next(row for row in cls.source_index if row["id"] == "uk-finance")
        cls.terms = next(row for row in cls.source_index if row["id"] == "uk-finance-terms")
        cls.practice = (ROOT / "knowledge/lenders/README.md").read_text(encoding="utf-8").lower()
        cls.skill = (ROOT / "skills/lender-certificates/SKILL.md").read_text(encoding="utf-8").lower()
        cls.checklist = (ROOT / "templates/LENDER_TRANSACTION_CHECKLIST.md").read_text(encoding="utf-8").lower()
        cls.report = (ROOT / "docs/source-verification/2026-11-28-uk-finance-lender-requirements.md").read_text(encoding="utf-8")

    def test_rule_separates_handbook_parts_and_keeps_human_approval_open(self):
        proposition = self.rule["proposition"].lower()
        scope = (self.rule["proposition"] + " " + self.rule["transitional_or_scope_note"]).lower()
        self.assertIn("part 1", proposition)
        self.assertIn("part 2", proposition)
        self.assertIn("part 3", proposition)
        self.assertIn("voluntary", scope)
        self.assertIn("403", scope)
        self.assertIn("bespoke", scope)
        self.assertFalse(self.rule["legal_reviewer_approved"])
        self.assertEqual("2026-11-29", self.rule["last_verified_date"])

    def test_source_index_records_authenticated_access_gap(self):
        self.assertEqual("2026-11-29", self.source["last_verified_date"])
        self.assertIn("authenticated_case_access_not_available", self.source["verification_status"])
        self.assertIn("blank", self.source["scope_note"].lower())

    def test_uk_finance_automated_monitor_is_disabled_under_publisher_terms(self):
        self.assertFalse(self.source["monitor"])
        self.assertFalse(self.terms["monitor"])
        self.assertIn("automated_handbook_monitoring_not_authorised", self.terms["verification_status"])
        self.assertIn("prior written consent", self.terms["scope_note"])

    def test_checklist_covers_requested_lender_transaction_controls(self):
        for phrase in (
            "priority searches", "bankruptcy searches", "environmental",
            "search indemnity", "cot", "separate representation",
            "deduction", "second charge", "delayed completion", "post-completion",
            "bridging", "lender confirmation",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.checklist)

    def test_skill_and_practice_preserve_handbook_and_bespoke_distinctions(self):
        for content in (self.practice, self.skill):
            self.assertIn("voluntary", content)
            self.assertIn("part 1", content)
            self.assertIn("part 2", content)
            self.assertIn("part 3", content)
            self.assertIn("403", content)
            self.assertIn("bridging", content)

    def test_review_record_keeps_issue_open_and_marks_product_gaps(self):
        self.assertIn("issue #9 remains open", self.report.lower())
        self.assertIn("no qualified solicitor approval", self.report.lower())
        self.assertIn("deductions", self.report.lower())
        self.assertIn("authorised", self.report.lower())


if __name__ == "__main__":
    unittest.main()
