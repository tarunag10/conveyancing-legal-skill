import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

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

    def test_unknown_word_binary_is_rejected_before_conversion(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx is not installed")
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            fake = root / "AP1.doc"
            fake.write_bytes(b"not an official document")
            with self.assertRaisesRegex(ValueError, "differs from the verified AP1"):
                populate_word(fake, root / "log.json", prepare(load_example("register-error")))
            self.assertEqual(list(root.iterdir()), [fake])
