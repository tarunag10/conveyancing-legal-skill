from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from conveyancing_skill.engine import load
from conveyancing_skill.hmlr_forms import prepare, RESERVED


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "hmlr"


class FormEvidenceTests(unittest.TestCase):
    def test_verified_source_manifest_and_panel_coverage(self):
        manifest = load("knowledge/forms/COMMON_HMLR_SOURCES.json")
        self.assertEqual(set(manifest), set(RESERVED))
        for code, form in manifest.items():
            keys = prepare({"form": code})["fields"]
            expected = {f"{panel}.review" for panel in range(1, form["panels"] + 1)}
            if code in {"OS1", "OS2"}:
                panel = 7 if code == "OS1" else 8
                expected.remove(f"{panel}.review")
                expected.add(f"{panel}.search_from_date")
            self.assertEqual(set(keys), expected)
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

    def test_mapped_values_only_and_prescribed_wording_reserved(self):
        reviewed = {"E": {"status": "reviewed", "document": "Fixture", "locator": "Row"}}
        entry = {"value": "full", "evidence": ["E"]}
        rows = prepare({"form": "CH1", "evidence": reviewed, "fields": {
            "2.nonexistent": entry, "7.charging_wording": entry, "7.title_guarantee": entry,
        }})["fields"]
        self.assertEqual(rows["2.nonexistent"]["status"], "unsupported")
        self.assertEqual(rows["7.charging_wording"]["status"], "reserved")
        self.assertEqual(rows["7.title_guarantee"]["status"], "draft_value")

    def test_catalogue_uses_common_verified_downloads(self):
        from conveyancing_skill.hmlr_form_catalogue import apply_verified_hmlr_sources
        source = load("knowledge/forms/COMMON_HMLR_SOURCES.json")["CH1"]
        old = {"code": "CH1", "file_revision_verified": False}
        updated = apply_verified_hmlr_sources([old], {"CH1": source})[0]
        self.assertTrue(updated["file_revision_verified"])
        self.assertFalse(old["file_revision_verified"])
        self.assertEqual(updated["official_word_sha256"], source["word"]["sha256"])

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
    def test_unsupported_checkbox_and_conflicting_os2_route_stay_manual(self):
        from conveyancing_skill.hmlr_word import populate_word

        sources = Path(os.environ["HMLR_WORD_SOURCE_DIR"])
        record = json.loads((EXAMPLES / "os2-evidence.json").read_text(encoding="utf-8"))
        entry = record["fields"]["9.reason"]
        entry["value"] = "Unsupported fictional option"
        record["fields"]["6.attached_plan_extent"] = {**entry, "value": "FICTIONAL CONFLICT"}
        record["fields"]["6.title_plan_extent"] = {**entry, "value": "OTHER FICTIONAL CONFLICT"}
        result = prepare(record)
        with TemporaryDirectory() as scratch:
            draft = populate_word(sources / "OS2.doc", result, Path(scratch))
        with ZipFile(BytesIO(draft)) as package:
            word = package.read("word/document.xml")
        self.assertNotIn(b"FICTIONAL CONFLICT", word)
        self.assertNotIn(b"Unsupported fictional option", word)
        for key in ("6.attached_plan_extent", "6.title_plan_extent", "9.reason"):
            self.assertEqual(result["fields"][key]["status"], "manual_review")
            self.assertIn(key, result["word_manual_fields"])
        self.assertEqual(result["fields"]["2.title_number"]["status"], "populated")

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
