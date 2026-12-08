from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from conveyancing_skill.engine import load
from conveyancing_skill.hmlr_forms import prepare, RESERVED


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "hmlr"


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


class WordMappingTests(unittest.TestCase):
    def test_each_synthetic_case_covers_mapped_fields_and_blanks(self):
        from conveyancing_skill.hmlr_word import CHECK_TARGETS, TEXT_TARGETS, _INLINE_TARGETS

        for path in sorted(EXAMPLES.glob("*-evidence.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            code = record["form"]
            with self.subTest(form=code):
                result = prepare(record)
                allowlist = (TEXT_TARGETS[code] | _INLINE_TARGETS.get(code, {}) | CHECK_TARGETS.get(code, {}))
                statuses = set()
                for field, entry in result["fields"].items():
                    statuses.add(entry["status"])
                    if entry["status"] == "draft_value":
                        self.assertIn(field, allowlist)
                        self.assertNotIn(int(field.split(".")[0]), RESERVED[code])
                self.assertIn("draft_value", statuses)
                self.assertIn("reserved", statuses)
                if code != "TR1":
                    self.assertIn("unsupported", statuses)
        self.assertEqual(
            {json.loads(path.read_text(encoding="utf-8"))["form"] for path in EXAMPLES.glob("*-evidence.json")},
            set(RESERVED),
        )

    def test_invalid_source_rejected_before_conversion(self):
        from conveyancing_skill.hmlr_word import populate_word

        with TemporaryDirectory() as scratch:
            folder = Path(scratch)
            wrong = folder / "wrong.doc"
            wrong.write_bytes(b"not the official source")
            with self.assertRaisesRegex(ValueError, "DS1 Word binary differs"):
                populate_word(wrong, prepare({"form": "DS1"}), folder)
            self.assertFalse((folder / "official.doc").exists())

    @unittest.skipUnless(os.environ.get("HMLR_WORD_SOURCE_DIR"), "Set HMLR_WORD_SOURCE_DIR for official Word render tests")
    def test_all_official_templates_render_with_synthetic_evidence(self):
        from zipfile import ZipFile

        from docx import Document
        from docx.oxml.ns import qn

        from conveyancing_skill.hmlr_word import CHECK_TARGETS, populate_word

        sources = Path(os.environ["HMLR_WORD_SOURCE_DIR"]).resolve()
        for path in sorted(EXAMPLES.glob("*-evidence.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            code = record["form"]
            with self.subTest(form=code), TemporaryDirectory() as scratch:
                result = prepare(record)
                draft = populate_word(sources / f"{code}.doc", result, Path(scratch))
                document = Document(BytesIO(draft))
                with ZipFile(BytesIO(draft)) as word:
                    xml = word.read("word/document.xml")
                self.assertNotIn(b"RESERVED SENTINEL", xml)
                self.assertNotIn(b"UNSUPPORTED SENTINEL", xml)
                self.assertEqual(result["word_manual_fields"], [])
                for field, entry in record["fields"].items():
                    actual = result["fields"][field]
                    if actual["status"] in {"blank", "reserved", "unsupported"}:
                        self.assertIsNone(actual["value"])
                        continue
                    self.assertEqual(actual["status"], "populated", field)
                    if field in CHECK_TARGETS.get(code, {}):
                        name = CHECK_TARGETS[code][field][entry["value"]]
                        boxes = document.element.xpath(f".//w:ffData[w:name/@w:val='{name}']//w:checked")
                        self.assertEqual([box.get(qn("w:val")) for box in boxes], ["1"])
                    else:
                        self.assertIn(entry["value"].encode(), xml)

    @unittest.skipUnless(os.environ.get("HMLR_WORD_SOURCE_DIR"), "Set HMLR_WORD_SOURCE_DIR for official Word render tests")
    def test_rejects_text_that_would_reflow_prescribed_panels(self):
        from conveyancing_skill.hmlr_word import populate_word

        record = json.loads((EXAMPLES / "ds1-evidence.json").read_text(encoding="utf-8"))
        record["fields"]["2.property"]["value"] = "Example place " * 200
        result = prepare(record)
        source = Path(os.environ["HMLR_WORD_SOURCE_DIR"]) / "DS1.doc"
        with TemporaryDirectory() as scratch, self.assertRaisesRegex(ValueError, "layout check failed"):
            populate_word(source, result, Path(scratch))
        self.assertEqual(result["fields"]["2.property"]["status"], "draft_value")
        self.assertNotIn("word_review", result)
