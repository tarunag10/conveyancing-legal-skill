"""Synthetic route-selection regression tests; never legal sign-off."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import TestCase

from conveyancing_skill.matter_rules import execution_preflight

ROOT = Path(__file__).resolve().parents[1]


class ElectronicSigningTests(TestCase):
    def issues(self, item):
        return {row['id']: row for row in execution_preflight({'execution': [item]})}

    def test_notice2_qes_fails_closed_on_missing_scope_and_signature_evidence(self):
        found = self.issues({'document_id': 'D-QES', 'signing_method': 'qes_notice2'})
        self.assertIn('EXEC-QES-SCOPE-D-QES', found)
        self.assertIn('EXEC-QES-HMLR-D-QES', found)
        self.assertIn('EXEC-LENDER-D-QES', found)
        self.assertIn('EXEC-APPROVAL-D-QES', found)

    def test_notice2_director_plus_witness_is_rejected_for_company(self):
        found = self.issues({'document_id': 'D-QES-CO', 'signing_method': 'qes_notice2',
                             'registered_estate': True, 'registrable_disposition': True,
                             'signatory_is_company': True, 'company_signing_mode': 'director_plus_witness'})
        self.assertEqual(found['EXEC-QES-COMPANY-D-QES-CO']['severity'], 'critical')

    def test_notice2_two_directors_does_not_suppress_independent_lender_and_approval_gates(self):
        found = self.issues({'document_id': 'D-QES-CO', 'signing_method': 'qes_notice2',
                             'registered_estate': True, 'registrable_disposition': True,
                             'signatory_is_company': True, 'company_signing_mode': 'two_directors',
                             'company_signatory_count': 2})
        self.assertNotIn('EXEC-QES-COMPANY-D-QES-CO', found)
        self.assertIn('EXEC-LENDER-D-QES-CO', found)
        self.assertIn('EXEC-APPROVAL-D-QES-CO', found)

    def test_notice2_rejects_split_or_amended_qes_instrument(self):
        found = self.issues({'document_id': 'D-QES', 'signing_method': 'qes_notice2',
                             'separate_counterparts_or_mixed_execution': True,
                             'qes_any_post_signature_edit': True})
        self.assertIn('EXEC-QES-SINGLE-D-QES', found)
        self.assertIn('EXEC-QES-INTEGRITY-D-QES', found)

    def test_notice2_complete_evidence_does_not_create_false_blocker(self):
        item = {
            'document_id': 'D-QES-OK', 'signing_method': 'qes_notice2',
            'document_kind': 'other_registrable_disposition',
            'signing_evidence_refs': ['e-signed-original', 'qualified-validation'],
            'signatory_capacity': 'registered proprietor', 'status': 'original_reviewed',
            'registered_estate': True, 'registrable_disposition': True,
            'effective_date_time_provided': True,
            'qes_effective_date_time_mechanism_validated_before_signing': True,
            'one_document_signed_by_all_required_signatories': True,
            'all_required_signatures_are_qes': True, 'qes_embedded_timestamps': True,
            'qes_ltv_enabled': True, 'qes_signature_validated': True,
            'final_document_integrity_verified': True,
            'notice2_form_and_signature_block_checked': True,
            'party_names_consistent_across_register_application_document_and_signer_identity': True,
            'registration_channel_drs_or_business_gateway': True,
            'lender_requirements_checked': True, 'lender_accepts_signing_method': True,
            'lender_signing_decision_ref': 'offer-and-written-instruction',
            'internal_signing_approval': True, 'internal_signing_approver': 'Supervising Solicitor',
            'internal_approval_date': '2026-12-02', 'internal_approval_ref': 'matter-review-record',
        }
        found = self.issues(item)
        self.assertFalse(any(code.startswith(('EXEC-QES-HMLR-', 'EXEC-QES-SCOPE-',
                                               'EXEC-LENDER-', 'EXEC-APPROVAL-', 'EXEC-EVIDENCE-'))
                             for code in found))

    def test_notice2_checks_transfer_charge_and_lease_forms_separately(self):
        expected = {'transfer': 'EXEC-QES-TRANSFER-D',
                    'charge': 'EXEC-QES-CHARGE-D',
                    'lease': 'EXEC-QES-LEASE-D'}
        for kind, code in expected.items():
            with self.subTest(kind=kind):
                found = self.issues({'document_id': 'D', 'signing_method': 'qes_notice2',
                                     'registered_estate': True, 'registrable_disposition': True,
                                     'document_kind': kind})
                self.assertIn(code, found)

    def test_notice1_corporate_borrower_is_blocked(self):
        found = self.issues({'document_id': 'D-DM', 'signing_method': 'digital_mortgage_notice1',
                             'document_kind': 'digital_mortgage', 'corporate_borrower': True})
        self.assertIn('EXEC-DM-CORPORATE-D-DM', found)

    def test_notice1_route_requires_digital_mortgage_instrument(self):
        found = self.issues({'document_id': 'D-TR1', 'signing_method': 'digital_mortgage_notice1',
                             'document_kind': 'transfer'})
        self.assertIn('EXEC-DM-KIND-D-TR1', found)

    def test_pg82_mercury_and_cces_are_not_digital_mortgage_routes(self):
        for method in ('mercury', 'conveyancer_certified'):
            with self.subTest(method=method):
                found = self.issues({'document_id': 'D-DM', 'signing_method': method,
                                     'document_kind': 'digital_mortgage'})
                self.assertIn('EXEC-PG82-DIGITAL-MORTGAGE-D-DM', found)

    def test_conventional_individual_deed_requires_attestation_and_delivery(self):
        found = self.issues({'document_id': 'D-WET', 'signing_method': 'conventional_deed',
                             'signatory_is_individual': True,
                             'deed_requires_attesting_witness': True})
        self.assertIn('EXEC-CONVENTIONAL-WITNESS-D-WET', found)
        self.assertIn('EXEC-CONVENTIONAL-D-WET', found)

    def test_mercury_deed_checks_representation_and_underlying_deed(self):
        found = self.issues({'document_id': 'D-MERCURY', 'signing_method': 'mercury',
                             'document_kind': 'transfer',
                             'deed_requires_attesting_witness': True})
        self.assertIn('EXEC-MERCURY-D-MERCURY', found)
        self.assertIn('EXEC-MERCURY-WITNESS-D-MERCURY', found)
        self.assertIn('EXEC-MERCURY-DEED-D-MERCURY', found)

    def test_qes_rules_sources_are_monitored_and_pending_review(self):
        sources = json.loads((ROOT / 'knowledge/legislation/source-index.json').read_text())
        expected = {'hmlr-pg85', 'hmlr-pg82', 'hmlr-notice-1-digital-mortgages',
                    'hmlr-notice-2-s91', 'lra-2002-s91', 'lrr-2003-r54a-54d',
                    'lpmp-1989-s1', 'ca-2006-s44', 'ca-2006-s46'}
        by_id = {item['id']: item for item in sources}
        self.assertTrue(expected.issubset(by_id))
        self.assertTrue(all(by_id[source_id]['monitor'] for source_id in expected))
        rules = json.loads((ROOT / 'knowledge/legislation/rules.json').read_text())
        rule_ids = {item['id'] for item in rules}
        self.assertTrue({'r-electronic-dispositions-s91', 'r-electronic-dispositions-lrr54',
                         'r-hmlr-pg85-qes', 'r-hmlr-pg82-electronic-signatures',
                         'r-hmlr-notice1-digital-mortgage',
                         'r-individual-deed-execution'}.issubset(rule_ids))


if __name__ == '__main__':
    import unittest
    unittest.main()
