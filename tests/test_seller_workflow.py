import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from conveyancing_skill.cli import main
from conveyancing_skill.engine import LegalReviewRequired, load, review_matter, workflow
from conveyancing_skill.handoff import export_actions, write_new_text


class SellerWorkflowTests(unittest.TestCase):
    def test_seller_stages_render_in_order_with_outstanding_gates(self):
        matter = workflow('registered-freehold-sale')
        stages = {stage['id']: stage for stage in matter['stages']}
        self.assertEqual(len(stages), 15)
        self.assertLess(list(stages).index('title'), list(stages).index('contract'))
        self.assertEqual(stages['contract']['dependencies'], ['title'])
        self.assertTrue(matter['profile']['human_approval_required'])
        for stage in stages.values():
            record = stage['work_record']
            self.assertEqual(record['status'], 'outstanding')
            self.assertEqual(record['human_review']['decision'], 'pending')
            self.assertEqual(record['completion_evidence'], [])
            self.assertEqual(
                [action['action'] for action in record['open_actions']],
                stage['mandatory_tasks'],
            )
        registration = stages['registration']['mandatory_tasks']
        self.assertTrue(any('buyer registration application' in task for task in registration))
        self.assertEqual(stages['registration']['dependencies'], ['completion'])

    def test_seller_aml_does_not_inherit_buyer_evidence(self):
        aml = next(s for s in workflow("registered-freehold-sale")["stages"] if s["id"] == "aml")
        self.assertNotIn("bank-issued statement evidence", aml["documents_required"])
        self.assertTrue(any("only where" in item for item in aml["documents_required"]))

    def test_unknown_stage_override_rejected_without_validate(self):
        profiles = load("knowledge/workflows/profiles.json")
        candidate = next(p for p in profiles if p["id"] == "registered-freehold-sale")
        candidate["stage_overrides"]["typo"] = {}
        stages = load("knowledge/workflows/stages.json")
        with patch("conveyancing_skill.engine.load", side_effect=[stages, profiles]):
            with self.assertRaisesRegex(LegalReviewRequired, "unknown stage override"):
                workflow("registered-freehold-sale")

    def test_workflow_output_never_clobbers_review_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "workflow.json"
            args = ["workflow", "registered-freehold-sale", "--output", str(path)]
            self.assertEqual(main(args), 0)
            self.assertEqual(json.loads(path.read_text())["profile"]["id"], "registered-freehold-sale")
            path.write_text("existing reviewed record")
            self.assertNotEqual(main(args), 0)
            self.assertEqual(path.read_text(), "existing reviewed record")

    def test_failed_writer_leaves_no_partial_final_or_hidden_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = Path(tmp) / "actions.csv"
            def fail(stream):
                stream.write("incomplete data")
                raise OSError("simulated write failure")
            with self.assertRaisesRegex(LegalReviewRequired, "complete new file"):
                write_new_text(result, fail)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_manual_export_contains_seller_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'actions.csv'
            export_actions(workflow('registered-freehold-sale'), path)
            with path.open(encoding='utf-8-sig', newline='') as file:
                rows = list(csv.DictReader(file))
        self.assertTrue(any(row['stage_id'] == 'mortgage' and 'shortfall' in row['action'] for row in rows))
        self.assertTrue(all(row['status'] == 'outstanding' and not row['owner'] for row in rows))

    def test_repayment_alone_does_not_prove_synthetic_charge_discharged(self):
        review = review_matter({
            'matter_id': 'SYNTHETIC-SELLER',
            'jurisdiction': 'England',
            'transaction_type': 'registered-freehold-sale',
            'charges': [{'id': 'C2', 'status': 'redeemed', 'evidence_type': 'payment_receipt'}],
        })
        self.assertIn('UNPROVEN_CHARGE_DISCHARGE', review['completion_blockers'])

    def test_existing_buyer_and_specialist_profiles_preserve_generic_stages(self):
        for profile in ('registered-freehold-purchase', 'commercial-disposal', 'auction-sale'):
            with self.subTest(profile=profile):
                stages = {stage['id']: stage for stage in workflow(profile)['stages']}
                self.assertEqual(stages['title']['dependencies'], ['contract'])
                self.assertIn('Select accurate application forms and edition', stages['registration']['mandatory_tasks'])
