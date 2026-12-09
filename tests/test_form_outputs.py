"""Public synthetic tests for private HMLR output publication."""
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from conveyancing_skill import form_outputs


@unittest.skipUnless(os.name == "posix", "Private HMLR output requires POSIX")
class FormOutputsTests(unittest.TestCase):
    def test_never_write_into_checkout_even_with_synthetic_marker(self):
        with TemporaryDirectory(dir=Path("/tmp").resolve()) as scratch:
            root = Path(scratch)
            (root / ".git").write_text("gitdir: fictional")
            with self.assertRaisesRegex(ValueError, "outside the Git checkout"):
                form_outputs.publish(root / "draft.json", {"synthetic": True})
            self.assertFalse((root / "draft.json").exists())

    def test_bundle_is_private_and_failed_write_exposes_no_final_output(self):
        with TemporaryDirectory(dir=Path("/tmp").resolve()) as scratch:
            out = Path(scratch) / "review"
            real_write = form_outputs._write

            def second_fails(path, data):
                if path.suffix == ".docx":
                    raise OSError("synthetic interruption")
                real_write(path, data)

            with patch.object(form_outputs, "_write", side_effect=second_fails):
                with self.assertRaises(OSError):
                    form_outputs.publish(out, {"fixture": True}, b"fictional review")
            self.assertEqual(list(out.parent.iterdir()), [])
            before = os.umask(0o000)
            try:
                form_outputs.publish(out, {"fixture": True}, b"fictional review")
                form_outputs.publish(out.parent / "log.json", {"fixture": True})
            finally:
                os.umask(before)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o700)
            for file in (*out.iterdir(), out.parent / "log.json"):
                self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
            with self.assertRaisesRegex(ValueError, "new output"):
                form_outputs.publish(out, {}, b"do not overwrite")
            self.assertEqual((out / "review.docx").read_bytes(), b"fictional review")
