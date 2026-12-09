import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from copy import deepcopy
from unittest.mock import patch

from conveyancing_skill.ap1 import prepare
from conveyancing_skill.ap1_word import populate_word


ROOT = Path(__file__).resolve().parents[1]


def load_example(name):
    return json.loads((ROOT / "examples" / "ap1" / f"{name}.json").read_text())


class AP1Tests(unittest.TestCase):
    def test_two_title_identity_continuity_and_blank_fields(self):
        report = prepare(load_example("two-title-name-change"))
        fields = report["fields"]
        self.assertEqual(fields["2.titles"]["value"], "ZZ100001, ZZ100002")
        self.assertEqual(fields["2.titles"]["evidence"], ["R1", "R2"])
        self.assertEqual(fields["4.total_fee"]["value"], "0")
        self.assertEqual(fields["1.postcode"]["status"], "blank")
        self.assertEqual(fields["15.signature"]["status"], "reserved")
        self.assertIn("APPROVAL REQUIRED", report["status"])

    def test_conflicting_title_evidence_withholds_combined_field_and_wording(self):
        data = load_example("two-title-name-change")
        data["evidence"]["R2"]["status"] = "disputed"
        fields = prepare(data)["fields"]
        self.assertEqual(fields["2.title.2"]["status"], "unsupported")
        self.assertIsNone(fields["2.titles"]["value"])
        self.assertIsNone(fields["4.application.1.wording"]["value"])

    def test_part_requires_description(self):
        data = load_example("register-error")
        data["titles"][0]["scope"]["value"] = "part"
        data["fields"]["3.scope"]["value"] = "part"
        report = prepare(data)
        self.assertIsNone(report["fields"]["3.scope"]["value"])
        self.assertTrue(any("plan reference" in item for item in report["open_checks"]))

    def test_fee_without_basis_withholds_total(self):
        data = load_example("register-error")
        del data["applications"][0]["fee_basis"]
        fields = prepare(data)["fields"]
        self.assertIsNone(fields["4.total_fee"]["value"])
        self.assertIsNone(fields["4.application.1.fee"]["value"])

    def test_signature_is_never_accepted_from_input(self):
        data = load_example("register-error")
        data["fields"]["15.signature"] = {"value": "Example", "evidence": ["I"]}
        with self.assertRaisesRegex(ValueError, "reserved"):
            prepare(data)

    def test_positive_total_and_decision_provenance(self):
        data = load_example("register-error")
        row = data["applications"][0]
        second = {**row, "fee": {"value": "4.50", "evidence": ["F"]}}
        data["applications"].append(second)
        fields = prepare(data)["fields"]
        self.assertEqual(fields["4.total_fee"]["value"], "24.50")
        self.assertGreaterEqual(set(fields["4.total_fee"]["evidence"]), {"F", "I", "T", "R3"})
        self.assertEqual(fields["4.application.2.fee"]["value"], "4.50")
        second["kind"] = {"value": "invalid", "evidence": ["T"]}
        fields = prepare(data)["fields"]
        self.assertIsNone(fields["4.total_fee"]["value"])
        self.assertIsNone(fields["4.application.1.fee"]["value"])
        self.assertIsNone(fields["4.application.2.fee"]["value"])

    def test_spaces_cannot_clear_required_or_part_checks(self):
        data = load_example("register-error")
        data["titles"][0]["scope"]["value"] = "part"
        data["fields"]["3.scope"]["value"] = "part"
        data["fields"]["3.part_description"] = {"value": "   ", "evidence": ["T"]}
        data["fields"]["7.name"]["value"] = "  "
        result = prepare(data)
        self.assertIsNone(result["fields"]["7.name"]["value"])
        self.assertIsNone(result["fields"]["3.scope"]["value"])
        self.assertTrue(any(x.startswith("7.name: complete") for x in result["open_checks"]))
        data["fields"]["3.part_description"]["value"] = "Part described in the instrument"
        result = prepare(data)
        self.assertEqual(result["fields"]["3.part_description"]["status"], "manual_review")
        data["fields"]["3.plan_reference"] = {"value": "Instrument plan, edge A", "evidence": ["T"]}
        self.assertEqual(prepare(data)["fields"]["3.scope"]["value"], "part")

    def test_registration_document_address_and_payment_questions(self):
        data = load_example("two-title-name-change")
        data["documents"] = []
        data["representation"]["value"] = "direct"
        data["fields"]["6.uk_number"]["value"] = " "
        data["fields"]["4.payment"] = {"value": "direct_debit", "evidence": ["I"]}
        report = prepare(data)
        issues = " ".join(report["open_checks"])
        for phrase in ("evidenced instruments", "identity route", "applicant's evidenced UK registration number", "paper payment"):
            self.assertIn(phrase, issues)
        self.assertIsNone(report["fields"]["4.payment"]["value"])
        data["applications"][0]["kind"]["value"] = "assent"
        self.assertIn("resulting service addresses", " ".join(prepare(data)["open_checks"]))
        data["applications"][0]["kind"]["value"] = "charge"
        self.assertIn("evidenced service addresses", " ".join(prepare(data)["open_checks"]))

    def test_rendered_overlap_distinguishes_adjacent_lines(self):
        from conveyancing_skill.ap1_word import _overlaps
        self.assertFalse(_overlaps(("x", 0, 0, 12, 12), ("y", 0, 10, 12, 22)))
        self.assertTrue(_overlaps(("x", 0, 0, 12, 12), ("y", 9, 2, 21, 14)))

    @unittest.skipUnless(os.name == "posix" and os.environ.get("HMLR_WORD_SOURCE_DIR"),
                         "Set HMLR_WORD_SOURCE_DIR for official AP1 Word render tests")
    def test_publish_failure_does_not_mark_fields_populated_or_prevent_retry(self):
        result = prepare(load_example("two-title-name-change"))
        before = deepcopy(result)
        source = Path(os.environ["HMLR_WORD_SOURCE_DIR"]) / "AP1.doc"
        with TemporaryDirectory(dir=Path("/tmp").resolve()) as scratch:
            output = Path(scratch) / "bundle"
            with patch("conveyancing_skill.ap1_word.publish", side_effect=OSError("synthetic publication failure")):
                with self.assertRaises(OSError):
                    populate_word(source, output, result)
            self.assertEqual(result, before)
            self.assertFalse(output.exists())
            populate_word(source, output, result)
            self.assertEqual(result["fields"]["2.titles"]["status"], "populated")
            self.assertEqual(set(item.name for item in output.iterdir()), {"evidence-log.json", "review.docx"})

    @unittest.skipUnless(os.name == "posix", "Word publication requires POSIX")
    def test_unknown_word_binary_is_rejected_before_conversion(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx is not installed")
        with TemporaryDirectory(dir=Path("/tmp").resolve()) as scratch:
            root = Path(scratch)
            fake = root / "AP1.doc"
            fake.write_bytes(b"not an official document")
            with self.assertRaisesRegex(ValueError, "differs from the verified AP1"):
                populate_word(fake, root / "log.json", prepare(load_example("register-error")))
            self.assertEqual(list(root.iterdir()), [fake])
