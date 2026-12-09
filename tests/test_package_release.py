"""Regression tests for tools/package_release.py using the committed HEAD tree."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from conveyancing_skill import __version__

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "package_release.py"


class PackageReleaseTests(unittest.TestCase):
    def test_head_archive_verifies_and_carries_release_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / f"conveyancing-legal-skill-v{__version__}.zip"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--ref", "HEAD", "--version", __version__, "--output", str(output)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_suffix(output.suffix + ".sha256").is_file())
            with zipfile.ZipFile(output) as archive:
                names = archive.namelist()
            prefix = f"conveyancing-legal-skill-v{__version__}/"
            self.assertIn(prefix + "tools/check_release_docs.py", names)
            self.assertIn(prefix + ".github/workflows/release.yml", names)

    def test_existing_archive_and_checksum_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "existing.zip"
            checksum = output.with_suffix(".zip.sha256")
            output.write_bytes(b"older archive")
            checksum.write_bytes(b"older checksum")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--version", __version__, "--output", str(output)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("Existing release archive differs", result.stderr)
            self.assertEqual(b"older archive", output.read_bytes())
            self.assertEqual(b"older checksum", checksum.read_bytes())

    def test_requested_version_must_match_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "mismatch.zip"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--ref", "HEAD", "--version", "0.0.0", "--output", str(output)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("does not match package metadata", result.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
