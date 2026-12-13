"""Regression tests for tools/check_release_docs.py. No network or client data."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "check_release_docs.py"


def run_checker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


class ReleaseDocsCheckTests(unittest.TestCase):
    def test_current_tree_passes(self):
        result = run_checker()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Release documentation check: PASS", result.stdout)

    def test_source_release_target_drift_fails(self):
        source = (ROOT / "README.md").read_text(encoding="utf-8")
        candidate_text, replacements = re.subn(
            r"(\*\*Source release target:\*\*\s*`v)[0-9]+\.[0-9]+\.[0-9]+(`)",
            r"\g<1>0.0.0\2", source,
        )
        self.assertEqual(1, replacements)
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "README.md"
            candidate.write_text(candidate_text, encoding="utf-8")
            result = run_checker("--readme", str(candidate))
        self.assertEqual(1, result.returncode)
        self.assertIn("README source release target: document says 0.0.0", result.stderr)

    def test_readme_count_drift_fails(self):
        source = (ROOT / "README.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "README.md"
            candidate.write_text(source.replace("**100 indexed forms**", "**98 indexed forms**"), encoding="utf-8")
            result = run_checker("--readme", str(candidate))
        self.assertEqual(1, result.returncode)
        self.assertIn("README.md forms: document says 98", result.stderr)

    def test_inventory_count_drift_fails(self):
        source = (ROOT / "docs" / "FEATURE_INVENTORY.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "FEATURE_INVENTORY.md"
            candidate.write_text(source.replace("| 39 matter-specific profiles |", "| 38 matter-specific profiles |"), encoding="utf-8")
            result = run_checker("--inventory", str(candidate))
        self.assertEqual(1, result.returncode)
        self.assertIn("docs/FEATURE_INVENTORY.md profiles: document says 38", result.stderr)

    def test_missing_claim_fails(self):
        source = (ROOT / "README.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "README.md"
            candidate.write_text(
                "\n".join(line for line in source.splitlines() if "profiles" not in line.lower()),
                encoding="utf-8",
            )
            result = run_checker("--readme", str(candidate))
        self.assertEqual(1, result.returncode)
        self.assertIn("README.md profiles: no claim found", result.stderr)


if __name__ == "__main__":
    unittest.main()
