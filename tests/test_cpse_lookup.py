"""CPSE metadata comes from the specialist publisher register, not stale catalogue rows."""
import unittest

from conveyancing_skill.engine import forms


class CPSELookupTests(unittest.TestCase):
    def test_old_and_official_codes_get_the_same_specialist_record(self):
        self.assertEqual(forms("cpse1"), forms("cpse.1"))
        self.assertEqual(forms("CPSE 1")[0]["code"], "CPSE.1")
        row = forms("CPSE3")[0]
        self.assertEqual(row["purpose"], "Grant of a new commercial lease")
        self.assertIn("Thomson Reuters", row["issuer"])
        self.assertIn("practicallaw.thomsonreuters.com", row["official_catalogue_url"])
        self.assertIsNone(row["official_download_link"])
        self.assertFalse(row["file_revision_verified"])
        self.assertTrue(row["publisher_word_landing_page"])

    def test_suite_lookup_includes_all_forms_and_related_requirements(self):
        self.assertEqual({r["code"] for r in forms("CPSE")}, {f"CPSE.{n}" for n in range(1, 8)})
        for code in ("RQ", "STER", "SCR"):
            self.assertIn(code, {row["code"] for row in forms(code)})
        self.assertIsNone(forms("CPSE.4")[0]["official_form_page_url"])
