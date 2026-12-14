import tempfile
import unittest
from pathlib import Path
try:
    from docx import Document
except ImportError:
    Document = None
from conveyancing_skill.extract import extract_document


@unittest.skipIf(Document is None, 'python-docx unavailable')
class WordOrderTests(unittest.TestCase):
    def test_interleaved_paragraphs_and_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'example.docx'
            doc = Document()
            doc.add_paragraph('before')
            doc.add_table(rows=1, cols=1).cell(0, 0).text = 'table middle'
            doc.add_paragraph('after')
            doc.save(path)
            result = extract_document(str(path))
            self.assertEqual([e['text'] for e in result['elements']], ['before', 'table middle', 'after'])
