"""Static integrity checks for the public InterBay practitioner reference."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "interbay-funding"

class InterbayFundingReferenceTests(unittest.TestCase):
    def test_controls_and_notice(self):
        data = json.loads((SKILL / "references" / "controls.json").read_text(encoding="utf-8"))
        ids = [item["id"] for item in data["controls"]]
        self.assertEqual(ids, [f"IB{i:02d}" for i in range(1, 17)])
        self.assertTrue(all(item["default_status"] == "outstanding" for item in data["controls"]))
        self.assertEqual(data["notice"]["clear_working_days"], 2)
        self.assertIs(data["notice"]["exclude_endpoints"], True)
        self.assertIs(data["notice"]["funding_time_guaranteed"], False)
        self.assertIs(data["source"]["private_source_bundled"], False)
        reference = (SKILL / "references" / "common-delays-and-release.md").read_text(encoding="utf-8")
        for control in ids:
            self.assertIn(control, reference)

    def test_routes_and_directory(self):
        for path in ("SKILL.md", "knowledge/workflows/ROUTER.md",
                     "knowledge/practice/LENDERS_AND_ILA.md", "skills/conveyancing-legal/SKILL.md",
                     "skills/lender-certificates/SKILL.md", "skills/matter-workbench/SKILL.md"):
            self.assertIn("interbay-funding/SKILL.md", (ROOT / path).read_text(encoding="utf-8"))
        directory = json.loads((ROOT / "knowledge/lenders/lender-directory.json").read_text(encoding="utf-8"))
        record = next(item for item in directory["lenders"] if item["slug"] == "interbay-commercial")
        self.assertEqual(record["research_status"], "lookup_only")
        self.assertTrue((ROOT / "templates/INTERBAY_FUNDING_TRACKER.md").is_file())

if __name__ == "__main__":
    unittest.main()
