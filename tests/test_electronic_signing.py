"""Synthetic route-selection regression tests; never legal sign-off."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import TestCase

from conveyancing_skill.matter_rules import execution_preflight
from conveyancing_skill.source_watch import watch

ROOT = Path(__file__).resolve().parents[1]


class ElectronicSigningTests(TestCase):
    def issues(self, item, **matter):
        return {row['id']: row for row in execution_preflight({'execution': [item], **matter})}

    @staticmethod
    def approvals(item, *, no_lender=False):
        prefixes = ['internal_approval']
        item.update(instrument_revision='synthetic-revision-a',
                    internal_signing_approval=True, internal_signing_approver='Synthetic Reviewer',
                    internal_approval_date='2026-12-09', internal_approval_ref='synthetic-review-log')
        if no_lender:
            prefixes.append('lender_nonapplicability')
            item.update(lender_signing_applicability='not_applicable',
                        lender_nonapplicability_reason='Synthetic unfinanced purchase',
                        lender_nonapplicability_evidence_ref='synthetic-instructions',
                        lender_nonapplicability_reviewed_by='Synthetic Reviewer')
        else:
            prefixes.append('lender_decision')
            item.update(lender_requirements_checked=True, lender_accepts_signing_method=True,
                        lender_signing_decision_ref='synthetic-offer')
        for prefix in prefixes:
            for field in ('document_id', 'instrument_revision', 'signing_method'):
                item[f'{prefix}_{field}'] = item[field]
        return item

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
            'signatory_type': 'individual', 'signatory_classification_evidence_ref': 'synthetic-identity',
            'notice2_agency_capacity': 'no_agent', 'notice2_agency_classification_ref': 'synthetic-signatures',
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
        }
        self.assertEqual(self.issues(self.approvals(item)), {})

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

    def test_missing_unknown_and_legacy_methods_fail_closed(self):
        for method in (None, '', 'qes_notice_2', ['qes_notice2'], {'method': 'qes_notice2'}):
            with self.subTest(method=method):
                item = {'document_id': 'D', 'signing_method': method, 'execution_route': 'individual_with_witness'}
                self.assertIn('EXEC-METHOD-D', self.issues(item))

    def test_malformed_ids_or_records_report_findings_instead_of_crashing(self):
        for bad in (None, 3, [], {}, '  '):
            with self.subTest(bad=bad):
                found = self.issues({'document_id': bad, 'signing_method': 'qes_notice2'})
                self.assertIn('EXEC-DOCUMENT-row-1', found)
                self.assertIn('EXEC-QES-HMLR-row-1', found)
        self.assertIn('EXEC-RECORD-row-1', self.issues('invalid'))

    def test_nonapplicability_is_evidenced_and_cannot_override_financed_matter(self):
        item = self.approvals({'document_id': 'D', 'signing_method': 'conventional_deed'}, no_lender=True)
        self.assertFalse(any(code.startswith('EXEC-LENDER-') for code in self.issues(item)))
        for financed in (
            {'lender': {'name': 'Synthetic lender'}}, {'roles': ['Borrower']}, {'securities': [{}]},
        ):
            with self.subTest(financed=financed):
                self.assertIn('EXEC-LENDER-D', self.issues(item, **financed))
        item['lender_nonapplicability_evidence_ref'] = ' '
        self.assertIn('EXEC-LENDER-D', self.issues(item))

    def test_changed_method_document_or_revision_invalidates_both_approvals(self):
        for field, changed in (
            ('signing_method', 'mercury'), ('instrument_revision', 'synthetic-revision-b'), ('document_id', 'D-NEW'),
        ):
            with self.subTest(field=field):
                item = self.approvals({'document_id': 'D', 'signing_method': 'conventional_deed'})
                self.assertNotIn('EXEC-APPROVAL-D', self.issues(item))
                self.assertNotIn('EXEC-LENDER-EVIDENCE-D', self.issues(item))
                item[field] = changed
                found = self.issues(item)
                self.assertIn('EXEC-APPROVAL-'+item['document_id'], found)
                self.assertIn('EXEC-LENDER-EVIDENCE-'+item['document_id'], found)

    def test_false_or_missing_flags_do_not_bypass_classification_or_witnesses(self):
        for method in ('conventional_deed', 'mercury', 'conveyancer_certified'):
            with self.subTest(method=method):
                item = {'document_id': 'D', 'signing_method': method,
                        'signatory_type': 'individual', 'signatory_is_individual': False,
                        'deed_requires_attesting_witness': False}
                found = self.issues(item)
                self.assertIn('EXEC-SIGNATORY-TYPE-D', found)
                self.assertIn('EXEC-WITNESS-APPLICABILITY-D', found)
                self.assertIn('EXEC-WIT-D', found)

    def test_attestation_needs_signature_name_and_full_address_without_legacy_route(self):
        baseline = {'document_id': 'D', 'signatory_type': 'individual',
                    'deed_requires_attesting_witness': True, 'witness_signature_verified': True,
                    'witness_name': 'Synthetic Witness', 'witness_address': 'Synthetic Address',
                    'witness_physically_present_for_signature': True, 'witness_attestation_complete': True,
                    'signatory_and_witness_use_same_platform_process': True}
        for method in ('conventional_deed', 'mercury', 'conveyancer_certified'):
            item = dict(baseline, signing_method=method)
            self.assertNotIn('EXEC-WIT-D', self.issues(item))
            for field in ('witness_signature_verified', 'witness_name', 'witness_address'):
                with self.subTest(method=method, field=field):
                    self.assertIn('EXEC-WIT-D', self.issues(dict(item, **{field: None})))

    def test_company_deed_mode_does_not_prove_actual_signatories(self):
        for method in ('conventional_deed', 'mercury', 'conveyancer_certified'):
            with self.subTest(method=method):
                item = {'document_id': 'D', 'signing_method': method, 'signatory_type': 'uk_company',
                        'company_signing_mode': 'two_directors', 'company_signatory_count': 2}
                self.assertIn('EXEC-COMPANY-SIGNATORIES-D', self.issues(item))
                item.update(company_required_signatories_verified_on_instrument=True,
                            company_signatory_evidence_ref='synthetic-original-signatures')
                self.assertNotIn('EXEC-COMPANY-SIGNATORIES-D', self.issues(item))

    def test_notice2_llp_requires_two_verified_member_signatures(self):
        item = {'document_id': 'D', 'signing_method': 'qes_notice2', 'signatory_type': 'llp',
                'notice2_llp_membership_and_signatures_verified': True, 'llp_member_signatory_count': 1}
        self.assertIn('EXEC-QES-LLP-D', self.issues(item))
        item.update(llp_member_signatory_count=2)
        self.assertIn('EXEC-QES-LLP-D', self.issues(item))
        item.update(notice2_llp_member_evidence_ref='synthetic-membership-and-signatures')
        self.assertNotIn('EXEC-QES-LLP-D', self.issues(item))

    def test_notice2_agent_requires_evidenced_individual_authority(self):
        item = {'document_id': 'D', 'signing_method': 'qes_notice2', 'signatory_type': 'individual',
                'notice2_agency_capacity': 'individual_agent'}
        self.assertIn('EXEC-QES-AGENT-AUTHORITY-D', self.issues(item))
        item.update(notice2_individual_agent_authority_verified=True,
                    notice2_individual_agent_authority_ref='synthetic-principal-authorisation')
        self.assertNotIn('EXEC-QES-AGENT-AUTHORITY-D', self.issues(item))
        item.update(signatory_type='uk_company', signer_is_agent_for_corporation=True)
        self.assertIn('EXEC-QES-AGENT-D', self.issues(item))
        self.assertIn('EXEC-QES-AGENT-AUTHORITY-D', self.issues(item))

    def test_notice1_accepts_verified_individual_joint_borrowers_not_assumed_ones(self):
        item = {'document_id': 'D', 'signing_method': 'digital_mortgage_notice1',
                'notice1_borrower_count': 2, 'corporate_borrower': False, 'corporate_joint_borrower': False}
        self.assertIn('EXEC-DM-BORROWERS-D', self.issues(item))
        item.update(notice1_all_borrowers_individual_registered_proprietors=True,
                    notice1_borrower_structure_evidence_ref='synthetic-title-records')
        self.assertNotIn('EXEC-DM-BORROWERS-D', self.issues(item))
        self.assertNotIn('EXEC-DM-CORPORATE-D', self.issues(item))
        self.assertIn('EXEC-DM-HMLR-D', self.issues(item))
        item.update(corporate_joint_borrower=True)
        self.assertIn('EXEC-DM-CORPORATE-D', self.issues(item))

    def test_signing_findings_have_method_specific_official_authority(self):
        cases = [
            ('conventional_deed', 'EXEC-CONVENTIONAL-D', 'practice-guide-8'),
            ('qes_notice2', 'EXEC-QES-HMLR-D', 'notice-2-under-rule-54c'),
            ('digital_mortgage_notice1', 'EXEC-DM-HMLR-D', 'notice-1-hm-land-registry'),
            ('mercury', 'EXEC-MERCURY-D', 'practice-guide-82'),
            ('conveyancer_certified', 'EXEC-CCES-D', 'practice-guide-82'),
        ]
        for method, issue_id, url_part in cases:
            with self.subTest(method=method):
                issue= self.issues({'document_id': 'D', 'signing_method': method})[issue_id]
                self.assertIn(url_part, issue['authority_url'])
                self.assertEqual('2026-12-09', issue['authority'])

    def test_repo_launcher_references_resolve_inside_repository(self):
        launcher=(ROOT / '.agents/skills/conveyancing-legal/SKILL.md')
        for relative in ('../../../SKILL.md', '../../../knowledge/practice/ELECTRONIC_SIGNING.md'):
            self.assertIn(relative, launcher.read_text())
            target=(launcher.parent / relative).resolve()
            self.assertTrue(target.is_relative_to(ROOT))
            self.assertTrue(target.is_file(), target)

    def test_qes_rules_sources_are_monitored_and_pending_review(self):
        sources = json.loads((ROOT / 'knowledge/legislation/source-index.json').read_text())
        expected = {'hmlr-pg85', 'hmlr-pg82', 'hmlr-notice-1-digital-mortgages',
                    'hmlr-notice-2-s91', 'lra-2002-s91', 'lrr-2003-r54a-54d',
                    'lpmp-1989-s1', 'ca-2006-s44', 'ca-2006-s46'}
        by_id = {item['id']: item for item in sources}
        self.assertTrue(expected.issubset(by_id))
        self.assertTrue(all(by_id[source_id]['monitor'] for source_id in expected))
        observed={row['source_id'] for row in watch()['sources']}
        self.assertTrue(expected.issubset(observed))
        rules = json.loads((ROOT / 'knowledge/legislation/rules.json').read_text())
        rule_ids = {item['id'] for item in rules}
        self.assertTrue({'r-electronic-dispositions-s91', 'r-electronic-dispositions-lrr54',
                         'r-hmlr-pg85-qes', 'r-hmlr-pg82-electronic-signatures',
                         'r-hmlr-notice1-digital-mortgage',
                         'r-individual-deed-execution'}.issubset(rule_ids))


if __name__ == '__main__':
    import unittest
    unittest.main()
