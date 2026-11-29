import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEW = {"agriculture-sale-purchase", "agricultural-tenancy", "commonhold", "equity-release", "residential-lease-grant", "right-to-buy-purchase", "right-to-manage", "rights-over-land", "new-build-sale", "registered-disposition-registration"}

class PropertyCategoryTests(unittest.TestCase):
    def test_profile_inventory(self):
        profiles = json.loads((ROOT / "knowledge/workflows/profiles.json").read_text(encoding="utf-8"))
        ids = {p["id"] for p in profiles}
        self.assertEqual(len(ids), len(profiles))
        self.assertTrue(NEW <= ids)
        self.assertGreaterEqual(len(ids), 38)
        for p in profiles:
            if p["id"] in NEW:
                self.assertTrue(p["human_approval_required"])
                self.assertTrue(p["priority_documents"] and p["mandatory_variation_tasks"])
                self.assertTrue(any("PROPERTY_CATEGORIES.md" in task for task in p["conditional_variation_tasks"]))

    def test_category_routing(self):
        guidance = (ROOT / "knowledge/practice/PROPERTY_CATEGORIES.md").read_text(encoding="utf-8")
        for profile in NEW:
            self.assertIn(f"`{profile}`", guidance)
        self.assertIn("Wales abolished", guidance)
        self.assertIn("Do not import collective-enfranchisement thresholds into RTM", guidance)
        self.assertIn("UNVERIFIED AT POINT OF USE", guidance)
        self.assertIn("No automatic certification", guidance)
        skill = (ROOT / "skills/property-categories/SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: property-categories\n"))
        self.assertTrue((ROOT / "templates/PROPERTY_CATEGORY_REVIEW.md").is_file())

    def test_versions(self):
        import re
        portable = json.loads((ROOT / "plugin.json").read_text())
        compat = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
        pkg = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M).group(1)
        runtime = re.search(r'^__version__ = "([^"]+)"', (ROOT / "src/conveyancing_skill/__init__.py").read_text(), re.M).group(1)
        self.assertEqual({portable["version"], compat["version"], pkg, runtime}, {portable["version"]})

if __name__ == "__main__":
    unittest.main()
