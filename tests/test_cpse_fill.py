import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from conveyancing_skill.cpse_fill import inspect, fill, sha

class CPSEFillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.docx"
        self.output = self.root / "draft.docx"
        with ZipFile(self.source, 'w') as z:
            z.writestr('word/document.xml', '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Fictional question A</w:t></w:r></w:p><w:p/><w:p><w:r><w:t>Fictional question B</w:t></w:r></w:p><w:p><w:r><w:tab/></w:r></w:p></w:body></w:document>''')
            z.writestr('word/header1.xml', '<fictional>publisher notice</fictional>')
        self.plan = {'source_sha256': sha(self.source), 'edits': [{'paragraph_index': 1, 'question_ref': 'A', 'answer': 'Fictional reply', 'evidence': 'Test D-01 p.1', 'confirmed_reply_target': True}]}
    def test_preserve(self):
        old = sha(self.source)
        self.assertTrue(inspect(self.source)['paragraphs'][1]['candidate_empty'])
        fill(self.source, self.plan, self.output)
        self.assertEqual(sha(self.source), old)
        self.assertEqual([p['text'] for p in inspect(self.output)['paragraphs']], ['Fictional question A', 'Fictional reply', 'Fictional question B', ''])
        with ZipFile(self.source) as a, ZipFile(self.output) as b:
            self.assertEqual(a.read('word/header1.xml'), b.read('word/header1.xml'))
    def test_question_rejected(self):
        self.plan['edits'][0]['paragraph_index'] = 0
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
        self.assertFalse(self.output.exists())
    def test_unconfirmed_rejected(self):
        self.plan['edits'][0]['confirmed_reply_target'] = False
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_wrong_hash_rejected(self):
        self.plan['source_sha256'] = 'invalid'
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_tab_rejected(self):
        self.plan['edits'][0]['paragraph_index'] = 3
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
    def test_existing_output_rejected(self):
        self.output.write_text('existing')
        with self.assertRaises(ValueError): fill(self.source, self.plan, self.output)
        self.assertEqual(self.output.read_text(), 'existing')
