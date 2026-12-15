"""Synthetic PG67/PG19 regression tests. No real certificate or approval."""
from copy import deepcopy
from unittest import TestCase
from conveyancing_skill.professional_eligibility import identity_findings, certificate_findings
from conveyancing_skill.matter_rules import registration_preflight, review
from conveyancing_skill.matter_store import new_matter
from conveyancing_skill.engine import review_matter


def identity(role, form="ID1", **extra):
    return dict(role=role, form=form, professional_evidence_ref="synthetic-register",
                professional_status_checked=True, identity_evidence_ref="synthetic-id",
                personal_conveyancing_authority_confirmed=True, **extra)


def restriction(role="authorised_conveyancer", designation="Solicitor", **extra):
    cert = dict(role=role, professional_designation=designation, signer_name="Synthetic Person",
                personal_conveyancing_authority_confirmed=True, professional_status_checked=True,
                professional_evidence_ref="synthetic-register",
                personally_signed=True, signed_in_own_name=True, first_person_certificate=True,
                restriction_wording_matched=True, authenticity_checked=True,
                certificate_evidence_ref="synthetic-certificate", signed_date="2026-12-14",
                signature_method="wet_ink")
    cert.update(extra)
    return dict(kind="form_ll", wording="Restriction in Form LL", status="satisfied_with_evidence",
                counter_fraud_certificate=cert, required=True, checked_by_human=True, evidence_ref="synthetic-OC")


class ProfessionalEligibilityTests(TestCase):
    def test_authorised_roles(self):
        for role, title in (("authorised_conveyancer", "Solicitor"),
                            ("authorised_conveyancer", "Licensed conveyancer"),
                            ("public_officer", "Public officer"),
                            ("cilex_conveyancing_practitioner", "CILEX Conveyancing Practitioner"),
                            ("chartered_legal_executive_conveyancing", "Chartered Legal Executive (Conveyancing)")):
            with self.subTest(role=role, title=title):
                self.assertEqual(identity_findings([identity(role)]), [])
                self.assertEqual(certificate_findings(restriction(role, title)), [])

    def test_identity_only(self):
        for role in ("chartered_legal_executive", "clc_licensed_probate_practitioner", "scottish_solicitor"):
            row = identity(role)
            row["personal_conveyancing_authority_confirmed"] = False
            self.assertEqual(identity_findings([row]), [])
            self.assertIn("ROLE", [r[0] for r in certificate_findings(restriction(role))])

    def test_paralegal_not_certifier_or_id1_verifier(self):
        self.assertTrue(identity_findings([identity("paralegal")]))
        self.assertTrue(certificate_findings(restriction("paralegal")))

    def test_id3_roles_and_conditions(self):
        for role in ("medical_doctor", "dentist", "chartered_or_certified_accountant",
                     "regulated_financial_adviser", "member_of_parliament", "member_of_senedd"):
            row = identity(role, "ID3", currently_practising=True,
                           independent_of_subject_and_transaction=True, id3_route_conditions_checked=True)
            self.assertEqual(identity_findings([row]), [])
            self.assertTrue(certificate_findings(restriction(role)))
            row["currently_practising"] = False
            self.assertTrue(identity_findings([row]))
            row["currently_practising"] = True
            row["independent_of_subject_and_transaction"] = False
            self.assertTrue(identity_findings([row]))
        self.assertTrue(identity_findings([identity("retired_police_officer", "ID3")]))

    def test_overseas_special_route(self):
        row = identity("overseas_lawyer_or_notary", resident_overseas=True,
                       uk_conveyancer_not_possible=True, local_practice_authority_confirmed=True,
                       authority_evidence_language_checked=True)
        self.assertEqual(identity_findings([row]), [])
        self.assertTrue(certificate_findings(restriction(row["role"])))
        row["uk_conveyancer_not_possible"] = False
        self.assertTrue(identity_findings([row]))

    def test_missing_authority(self):
        self.assertTrue(certificate_findings(restriction(personal_conveyancing_authority_confirmed=False)))
        self.assertTrue(certificate_findings(restriction(professional_evidence_ref=" ")))
        self.assertTrue(certificate_findings(restriction(professional_status_checked="true")))

    def test_cilex_designations(self):
        for title in ("CILEX Practitioner", "Chartered Legal Executive", "", "Solicitor"):
            self.assertTrue(certificate_findings(restriction("chartered_legal_executive_conveyancing", title)))
        self.assertTrue(certificate_findings(restriction(designation="CILEX Practitioner")))

    def test_personal_signature(self):
        for key in ("personally_signed", "signed_in_own_name", "first_person_certificate",
                    "restriction_wording_matched", "authenticity_checked"):
            self.assertTrue(certificate_findings(restriction(**{key: False})))
        self.assertTrue(certificate_findings(restriction(signer_name=" ")))

    def test_simple_electronic_does_not_cure_eligibility(self):
        flags = dict(signature_method="simple_electronic", intent_to_authenticate_confirmed=True, pg82_section7_checked=True)
        self.assertEqual(certificate_findings(restriction(**flags)), [])
        self.assertTrue(certificate_findings(restriction("paralegal", **flags)))
        self.assertTrue(certificate_findings(restriction(signature_method="simple_electronic")))
        self.assertTrue(certificate_findings(restriction(**flags, signed_date="2026-12-13")))
        self.assertTrue(certificate_findings(restriction(**flags, signed_date="not-a-date")))

    def test_company_counter_fraud_and_text_recognition(self):
        for wording in ("company counter-fraud restriction", "same company as the proprietor",
                        "same person as the proprietor", "Form LL"):
            row = dict(wording=wording, status="satisfied_with_evidence")
            self.assertTrue(certificate_findings(row))
        row = restriction()
        row["kind"] = "company_counter_fraud"
        self.assertTrue(certificate_findings(row))
        row["counter_fraud_certificate"]["company_officer_requirements_reviewed"] = True
        self.assertEqual(certificate_findings(row), [])

    def test_generic_restrictions_and_alternative(self):
        self.assertEqual(certificate_findings({"wording":"management company consent"}), [])
        row = {"kind":"form_ll", "wording":"Form LL", "compliance_route":"other"}
        self.assertTrue(certificate_findings(row))
        row.update(alternative_route_evidence_ref="synthetic-removal",
                   alternative_route_reviewed_by_practitioner=True)
        self.assertEqual(certificate_findings(row), [])
        row["counter_fraud_certificate"] = restriction("paralegal")["counter_fraud_certificate"]
        self.assertIn("ROUTE-CONFLICT", [r[0] for r in certificate_findings(row)])

    def test_malformed_inputs(self):
        for row in (None, {}, {"role":[]}, {"form":{}}):
            self.assertTrue(identity_findings([row]))
        self.assertTrue(identity_findings({}))
        row = restriction(role=[])
        self.assertTrue(certificate_findings(row))

    def test_marked_satisfied_cannot_bypass_workbench_or_engine(self):
        row = restriction("paralegal")
        m = new_matter("synthetic-47", "England", "purchase")
        m["registration"] = {"restrictions":[row]}
        ids = {x["id"] for x in registration_preflight(m)}
        self.assertIn("REG-CERT-1-ROLE", ids)
        result = review(m)
        self.assertFalse(result["ready_to_file"])
        self.assertFalse(result["ready_to_certify"])
        self.assertIn("LEGAL-SIGNOFF", {x["id"] for x in result["issues"]})
        row = deepcopy(row); row["status"] = "verified"
        result = review_matter({"matter_id":"synthetic-47","jurisdiction":"England","documents":[], "restrictions":[row]})
        self.assertIn("REG-CERT-1-ROLE", result["completion_blockers"])

    def test_valid_record_never_authorises_filing(self):
        m = new_matter("synthetic-48", "Wales", "purchase")
        m["registration"] = {"restrictions":[restriction()], "identity_verifications":[identity("chartered_legal_executive")]}
        result = review(m)
        self.assertFalse(any(x["id"].startswith("REG-CERT") for x in result["issues"]))
        self.assertFalse(result["ready_to_file"])
        self.assertFalse(result["ready_to_certify"])
