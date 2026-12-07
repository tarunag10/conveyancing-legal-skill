import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from conveyancing_skill.initial_enquiries import generate, validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "initial_enquiries"


def fixture(name):
    return json.loads((EXAMPLES / name / "Reviewed_Input.json").read_text())


class InitialEnquiriesTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "revision"

    def test_all_four_profiles(self):
        from docx import Document

        for profile, expected in (("freehold", 2), ("leasehold", 2), ("commercial", 2), ("auction", 1)):
            with self.subTest(profile=profile):
                output = self.output / profile
                data = fixture(profile)
                generate(data, output)
                doc = Document(output / "Enquiries_Raised.docx")
                rows = [row for table in doc.tables for row in list(table.rows)[1:]]
                self.assertEqual(len(rows), expected)
                tracker = json.loads((output / "Enquiry_Tracker.json").read_text())
                self.assertEqual(tracker["review_status"], "pending")
                items = {item["enquiry_number"]: item for item in tracker["items"] if item["enquiry_number"]}
                for number, row in enumerate(rows, 1):
                    self.assertTrue(row.cells[0].text.startswith(f"{number}. "))
                    self.assertIn(items[number]["question"], row.cells[0].text)
                    self.assertTrue(all(cell.text == "" for cell in row.cells[1:]))
                    self.assertEqual(items[number]["replies"], [])
                    self.assertEqual(items[number]["status"], "outstanding")
                with ZipFile(output / "Enquiries_Raised.docx") as file:
                    document_xml = file.read("word/document.xml")
                    self.assertIn(b"w:tblHeader", document_xml)
                    self.assertIn(b"w:cantSplit", document_xml)
                    self.assertIn(b"PAGE", file.read("word/footer1.xml"))

    def test_internal_evidence_and_answered_issues_are_omitted_from_word(self):
        for profile, private_text in (("freehold", "shed is included"), ("leasehold", "lender condition")):
            output = self.output / profile
            generate(fixture(profile), output)
            self.assertIn(private_text, (output / "Internal_Evidence.md").read_text())
            with ZipFile(output / "Enquiries_Raised.docx") as file:
                self.assertNotIn(private_text.encode(), file.read("word/document.xml"))

    def test_auction_without_contract_review_is_rejected(self):
        data = fixture("auction")
        del data["issues"][0]["constraint_check"]
        with self.assertRaisesRegex(ValueError, "constraint_check"):
            validate(data)

    def test_unknown_source_is_rejected(self):
        data = fixture("freehold")
        data["issues"][0]["sources"][0]["document_id"] = "UNLISTED"
        with self.assertRaisesRegex(ValueError, "Unknown document"):
            generate(data, self.output)
        self.assertFalse(self.output.exists())

    def test_internal_source_cannot_be_disclosed(self):
        data = fixture("leasehold")
        data["issues"][0]["sources"][0]["document_id"] = "D-03"
        with self.assertRaisesRegex(ValueError, "seller-shared"):
            validate(data)

    def test_superseded_source_cannot_anchor_seller_enquiry(self):
        data = fixture("freehold")
        data["documents"][0]["status"] = "superseded"
        with self.assertRaisesRegex(ValueError, "seller-shared"):
            validate(data)

    def test_duplicate_question_is_rejected(self):
        data = fixture("freehold")
        data["issues"][1]["question"] = data["issues"][0]["question"].upper().replace(".", "!")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate(data)

    def test_missing_document_has_separate_classification(self):
        data = fixture("commercial")
        del data["issues"][0]["missing_document"]
        with self.assertRaisesRegex(ValueError, "missing_document"):
            validate(data)

    def test_no_external_questions_is_a_valid_draft(self):
        from docx import Document

        data = fixture("freehold")
        for issue in data["issues"]:
            issue["recipient"] = "internal"
        generate(data, self.output)
        doc = Document(self.output / "Enquiries_Raised.docx")
        self.assertFalse(doc.tables)
        self.assertTrue(any("No seller enquiries" in p.text for p in doc.paragraphs))

    def test_mixed_tenure_and_use_can_be_combined_with_auction(self):
        data = fixture("auction")
        data["matter"].update(tenure="mixed", use="mixed", titles=["DEMO-001", "DEMO-002"])
        generate(data, self.output)
        self.assertIn("mixed | mixed | auction", (self.output / "Internal_Evidence.md").read_text())

    def test_later_replies_are_never_overwritten_by_regeneration(self):
        data = fixture("freehold")
        generate(data, self.output)
        path = self.output / "Enquiry_Tracker.json"
        tracker = json.loads(path.read_text())
        tracker["items"][0]["replies"].append({"answer": "Copy transfer supplied", "supporting_documents": ["D-04"]})
        path.write_text(json.dumps(tracker))
        with self.assertRaises(FileExistsError):
            generate(data, self.output)
        self.assertEqual(json.loads(path.read_text()), tracker)

    def test_failed_render_removes_partial_revision(self):
        from unittest.mock import patch

        with patch("conveyancing_skill.initial_enquiries.write_schedule", side_effect=OSError):
            with self.assertRaises(OSError):
                generate(fixture("freehold"), self.output)
        self.assertFalse(self.output.exists())
