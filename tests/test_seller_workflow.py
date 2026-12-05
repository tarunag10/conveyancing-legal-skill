import csv
import tempfile
import unittest
from pathlib import Path

from conveyancing_skill.engine import review_matter, workflow
from conveyancing_skill.handoff import export_actions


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
