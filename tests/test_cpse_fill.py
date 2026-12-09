import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile
try:
    from conveyancing_skill import cpse_fill
except ModuleNotFoundError as exc:
    if exc.name != "lxml":
        raise
    raise unittest.SkipTest("CPSE Word tests require the optional documents extra") from exc

inspect, fill, sha = cpse_fill.inspect, cpse_fill.fill, cpse_fill.sha

class CPSEFillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.docx"
        self.output = self.root / "draft.docx"
        with ZipFile(self.source, 'w') as z:
            z.writestr('word/document.xml', '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Fictional question A</w:t></w:r></w:p><w:p><w:r><w:rPr><w:b/></w:rPr></w:r></w:p><w:p><w:r><w:t>Fictional question B</w:t></w:r></w:p><w:p><w:r><w:tab/></w:r></w:p></w:body></w:document>''')
            z.writestr('word/header1.xml', '<fictional>publisher notice</fictional>')
        self.plan = {'source_sha256': sha(self.source), 'edits': [{'paragraph_index': 1, 'question_ref': 'A', 'answer': 'Fictional reply', 'evidence': 'Test D-01 p.1', 'confirmed_reply_target': True}]}
    @unittest.skipUnless(os.name == "posix", "private publication needs POSIX")
    def test_preserve(self):
        old = sha(self.source)
        self.assertTrue(inspect(self.source)['paragraphs'][1]['candidate_empty'])
        fill(self.source, self.plan, self.output)
        self.assertEqual(sha(self.source), old)
        self.assertEqual([p['text'] for p in inspect(self.output)['paragraphs']], ['Fictional question A', 'Fictional reply', 'Fictional question B', ''])
        with ZipFile(self.source) as a, ZipFile(self.output) as b:
            self.assertEqual(a.read('word/header1.xml'), b.read('word/header1.xml'))
            root = cpse_fill.parse(b.read(cpse_fill.MAIN))
            self.assertEqual(root.xpath(
                "//w:r[w:t='Fictional reply']/w:rPr/w:b", namespaces=cpse_fill.NS
            )[0].tag, cpse_fill.tag("b"))
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
    def test_question_rejected(self):
        self.plan['edits'][0]['paragraph_index'] = 0
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
        self.assertFalse(self.output.exists())
    def test_unconfirmed_rejected(self):
        self.plan['edits'][0]['confirmed_reply_target'] = False
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_wrong_hash_rejected(self):
        self.plan['source_sha256'] = 'f' * 64
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_tab_rejected(self):
        self.plan['edits'][0]['paragraph_index'] = 3
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_existing_output_rejected(self):
        self.output.write_text('existing')
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
        self.assertEqual(self.output.read_text(), 'existing')

    def test_snapshot_remains_digest_bound(self):
        from io import BytesIO
        from hashlib import sha256
        data = self.source.read_bytes()
        digest = sha256(data).hexdigest()

        def snapshot(path):
            self.source.write_bytes(b"changed after snapshot")
            return data, digest

        with patch.object(cpse_fill, "read_snapshot", side_effect=snapshot):
            info = inspect(self.source)
        self.assertEqual(info["source_sha256"], digest)
        self.assertIn("Fictional question A", [p["text"] for p in info["paragraphs"]])
        with ZipFile(BytesIO(data)) as document:
            self.assertIn(cpse_fill.MAIN, document.namelist())

    def test_bounds_checked_before_reading_parts(self):
        for name, limit in (("MAX_MEMBER_BYTES", 8), ("MAX_EXPANDED_BYTES", 8), ("MAX_MEMBERS", 1), ("MAX_DIRECTORY_BYTES", 8)):
            with self.subTest(name=name), patch.object(cpse_fill, name, limit):
                with patch.object(ZipFile, "read", side_effect=AssertionError("part was read")):
                    with self.assertRaisesRegex(ValueError, "limit"):
                        inspect(self.source)

    def test_formatting_revision_in_additional_part_is_rejected(self):
        for rev in ("rPrChange", "pPrChange"):
            with self.subTest(revision=rev):
                fixture = self.root / f"{rev}.docx"
                with ZipFile(self.source) as original, ZipFile(fixture, "w") as z:
                    for n in original.namelist():
                        z.writestr(n, original.read(n))
                    z.writestr("word/footer1.xml",
                               f'<w:ftr xmlns:w="{cpse_fill.W}"><w:{rev}/></w:ftr>')
                with self.assertRaisesRegex(ValueError, "tracked revisions"):
                    inspect(fixture)

    @unittest.skipUnless(os.name == "posix", "private publication needs POSIX")
    def test_output_inside_worktree_is_rejected(self):
        checkout = self.root / "checkout"
        checkout.mkdir(mode=0o700)
        (checkout / ".git").write_text("gitdir: ../example")
        output = checkout / "draft.docx"
        with self.assertRaisesRegex(ValueError, "outside every Git checkout"):
            fill(self.source, self.plan, output)
        self.assertFalse(output.exists())

    @unittest.skipUnless(os.name == "posix", "private publication needs POSIX")
    def test_staging_failure_does_not_publish_or_leave_files(self):
        with patch.object(cpse_fill.os, "fsync", side_effect=OSError("fictional write failure")):
            with self.assertRaisesRegex(OSError, "fictional write failure"):
                fill(self.source, self.plan, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob(".cpse-*")), [])
        fill(self.source, self.plan, self.output)
        self.assertTrue(self.output.is_file())

    @unittest.skipUnless(os.name == "posix", "private publication needs POSIX")
    def test_shared_output_parent_refused(self):
        shared = self.root / "shared"
        shared.mkdir()
        shared.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "private output directory"):
            fill(self.source, self.plan, shared / "draft.docx")
        self.assertEqual(list(shared.iterdir()), [])
