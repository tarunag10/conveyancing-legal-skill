import unittest

from conveyancing_skill.engine import load
from conveyancing_skill.hmlr_forms import prepare, RESERVED


class FormEvidenceTests(unittest.TestCase):
    def test_verified_source_manifest_and_panel_coverage(self):
        manifest = load("knowledge/forms/COMMON_HMLR_SOURCES.json")
        self.assertEqual(set(manifest), set(RESERVED))
        for code, form in manifest.items():
            self.assertEqual(len(prepare({"form": code})["fields"]), form["panels"])
            for kind in ("word", "pdf"):
                self.assertRegex(form[kind]["sha256"], r"^[a-f0-9]{64}$")
                self.assertTrue(form[kind]["url"].startswith("https://assets.publishing.service.gov.uk/"))

    def test_signatures_and_missing_evidence_are_withheld(self):
        log = prepare({"form": "TR1", "fields": {
            "5.name": {"value": "Synthetic buyer", "evidence": ["missing"]},
            "12.signature": {"value": "Synthetic seller"},
        }})
        self.assertIsNone(log["fields"]["5.name"]["value"])
        self.assertEqual(log["fields"]["5.name"]["status"], "unsupported")
        self.assertEqual(log["fields"]["12.signature"]["status"], "reserved")
        self.assertIsNone(log["fields"]["12.signature"]["value"])

    def test_unknown_panel_rejected(self):
        with self.assertRaisesRegex(ValueError, "no panel 11"):
            prepare({"form": "OS2", "fields": {"11.value": {"value": "unused"}}})
