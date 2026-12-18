"""Fictional layout checks: text presence is not legal correctness."""
import hashlib
import os
import sys
from unittest.mock import patch, PropertyMock
from types import SimpleNamespace
import tempfile
import unittest
from pathlib import Path
from conveyancing_skill.engine import LegalReviewRequired
from conveyancing_skill.extract import extract_document
from conveyancing_skill.pdfplumber_adapter import (
    MAX_PAGES, MAX_PAGE_GLYPHS, MAX_FILE_BYTES, _extract_snapshot, _snapshot,
    _validate_table, _table_geometry, parse_pdf,
)
from conveyancing_skill.structured_document import Box

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from PIL import Image, ImageDraw
    from pypdf import PdfReader, PdfWriter
    import pdfplumber
except ImportError:
    if os.environ.get("REQUIRE_STRUCTURED_PDF") == "1":
        raise
    pdfplumber = None

@unittest.skipUnless(pdfplumber, 'requires pdfplumber, pypdf, reportlab and Pillow')
class StructuredDocumentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def path(self, name):
        return self.root / name

    def test_multicolumn_order_is_approximate_not_certified(self):
        path = self.path('contract.pdf'); c = canvas.Canvas(str(path), pagesize=(500, 600))
        c.drawString(30, 570, 'CONTRACT PACK')
        for x, y, text in [(30, 520, 'LEFT FIRST'), (30, 490, 'LEFT SECOND'), (280, 520, 'RIGHT FIRST'), (280, 490, 'RIGHT SECOND')]:
            c.drawString(x, y, text)
        c.save(); doc = parse_pdf(str(path)); page = doc.pages[0]
        self.assertEqual(doc.sha256, hashlib.sha256(path.read_bytes()).hexdigest())
        words = [e.text for e in page.elements if e.kind == 'text']
        for token in ('LEFT', 'RIGHT', 'FIRST', 'SECOND'): self.assertIn(token, words)
        self.assertEqual(page.reading_order, 'geometric_top_to_bottom_approximation')
        self.assertTrue(page.visual_inspection_required)
        self.assertTrue(any('not verified reading order' in w for w in page.warnings))
        self.assertLess(words.index('RIGHT'), len(words) - 2)
        self.assertTrue(any(e.kind == 'heading' for e in page.elements))
        self.assertTrue(extract_document(str(path))['elements'])

    def test_ruled_and_borderless_table_candidates(self):
        path = self.path('lease.pdf'); c = canvas.Canvas(str(path), pagesize=(500, 600))
        c.drawString(30, 570, 'LEASE SCHEDULE')
        for y, cells in [(520, ('LEASE', 'TERM', 'RENT')), (490, ('ALPHA', '99 YEARS', 'GBP 100')), (460, ('BETA', '125 YEARS', 'GBP 200'))]:
            for x, text in zip((40, 200, 350), cells): c.drawString(x, y, text)
        c.save(); default = parse_pdf(str(path)); page = parse_pdf(str(path), borderless_tables=True).pages[0]
        self.assertFalse(any(e.detection == 'borderless_candidate' for e in default.pages[0].elements))
        tables = [e for e in page.elements if e.detection == 'borderless_candidate']; self.assertTrue(tables)
        table = tables[0]
        nonblank = [(row, boxes) for row, boxes in zip(table.rows, table.cell_boxes) if any(row)]
        self.assertEqual([row for row, _ in nonblank], [
            ['LEASE', 'TERM', 'RENT'], ['ALPHA', '99 YEARS', 'GBP 100'], ['BETA', '125 YEARS', 'GBP 200']])
        for row, boxes in nonblank:
            self.assertEqual(len(row), len(boxes))
            self.assertEqual([round(box.x0) for box in boxes], [40, 200, 350])
            self.assertLess(boxes[0].x0, boxes[1].x0)
            self.assertLess(boxes[1].x0, boxes[2].x0)
        self.assertEqual(sorted(boxes[0].top for _, boxes in nonblank),
                         [boxes[0].top for _, boxes in nonblank])
        self.assertTrue(any('candidates may' in w for w in page.warnings))
        total = sum(len(e.text) + sum(len(cell or '') for row in e.rows for cell in row) for e in page.elements)
        with self.assertRaisesRegex(LegalReviewRequired, 'text exceeds'):
            parse_pdf(str(path), borderless_tables=True, max_chars=total - 1)
        self.assertEqual(parse_pdf(str(path), borderless_tables=True, max_chars=total).pages[0], page)
        ruled = self.path('title.pdf'); c = canvas.Canvas(str(ruled), pagesize=(400, 400))
        c.grid([30, 190, 370], [300, 270, 240]); c.drawString(35, 280, 'AB123456'); c.drawString(195, 280, 'Freehold'); c.save()
        table = next(e for e in parse_pdf(str(ruled)).pages[0].elements if e.detection == 'ruled_candidate')
        self.assertEqual(table.rows[0], ['AB123456', 'Freehold'])

    def test_rotation_coordinates_on_rendered_page(self):
        original = self.path('offer.pdf'); c = canvas.Canvas(str(original), pagesize=(400, 600))
        c.drawString(50, 500, 'LENDER OFFER'); c.save()
        p = PdfReader(str(original)).pages[0]; p.rotate(90); writer = PdfWriter(); writer.add_page(p)
        path = self.path('rotated.pdf')
        with path.open('wb') as out: writer.write(out)
        page = parse_pdf(str(path)).pages[0]; self.assertEqual(page.rotation, 90)
        self.assertTrue(any('rotated' in w for w in page.warnings))
        word = next(e for e in page.elements if e.kind == 'text' and 'LENDER' in e.text)
        self.assertTrue(0 <= word.bbox.x0 < word.bbox.x1 <= page.width)
        self.assertTrue(0 <= word.bbox.top < word.bbox.bottom <= page.height)
        with pdfplumber.open(path) as pdf:
            image = pdf.pages[0].to_image(resolution=144).original.convert('L'); box = word.bbox
            crop = image.crop((int(box.x0*2), int(box.top*2), int(box.x1*2)+1, int(box.bottom*2)+1))
            self.assertLess(crop.getextrema()[0], 128)

    def test_crop_box_is_reported(self):
        original = self.path('uncropped.pdf'); c = canvas.Canvas(str(original), pagesize=(400, 600))
        c.drawString(50, 500, 'VISIBLE CONDITION'); c.drawString(50, 50, 'OUTSIDE CROP'); c.save()
        page = PdfReader(str(original)).pages[0]; page.cropbox.lower_left = (0, 100)
        writer = PdfWriter(); writer.add_page(page); path = self.path('cropped.pdf')
        with path.open('wb') as out: writer.write(out)
        result = parse_pdf(str(path)).pages[0]
        self.assertTrue(any('Crop box differs' in w for w in result.warnings))
        self.assertTrue(result.visual_inspection_required)
        self.assertIn('VISIBLE', [e.text for e in result.elements])

    def test_partial_scan_flags_even_when_text_exists(self):
        path = self.path('mixed.pdf'); c = canvas.Canvas(str(path), pagesize=(400, 500))
        c.drawString(30, 470, 'LENDER OFFER')
        image = Image.new('RGB', (200, 50), 'white'); ImageDraw.Draw(image).text((10, 10), 'SCANNED CONDITION', fill='black')
        c.drawImage(ImageReader(image), 30, 300, 300, 75); c.showPage()
        c.drawImage(ImageReader(image), 30, 300, 300, 75); c.showPage(); c.drawString(10, 10, ' '); c.showPage(); c.save()
        result = parse_pdf(str(path)); self.assertTrue(any(e.text == 'LENDER' for e in result.pages[0].elements))
        for page in result.pages[:2]:
            self.assertTrue(page.ocr_may_be_required); self.assertTrue(page.visual_inspection_required)
            self.assertTrue(any('Images present' in w for w in page.warnings))
        for page in result.pages[1:]: self.assertTrue(any('No extractable text' in w for w in page.warnings))
        self.assertNotIn('SCANNED CONDITION', str(result.to_dict()))

    def test_encrypted_even_with_empty_password_is_refused(self):
        path = self.path('encrypted.pdf'); writer = PdfWriter(); writer.add_blank_page(400, 400); writer.encrypt('')
        with path.open('wb') as out: writer.write(out)
        with self.assertRaisesRegex(LegalReviewRequired, 'Encrypted PDF'): parse_pdf(str(path))

    def test_rejections(self):
        for kwargs in ({}, {'max_chars': True}, {'borderless_tables': 'yes'}):
            with self.assertRaises(LegalReviewRequired): parse_pdf('/missing.pdf', **kwargs)
        path = self.path('large.pdf'); c = canvas.Canvas(str(path)); c.drawString(10, 100, 'Some words'); c.save()
        with self.assertRaises(LegalReviewRequired): parse_pdf(str(path), max_chars=1)


    def test_page_count_refused_before_provider_pages_or_layout(self):
        path = self.path('many.pdf')
        writer = PdfWriter()
        for _ in range(MAX_PAGES + 1):
            writer.add_blank_page(20, 20)
        # Lie about /Count: count actual yielded pages, not metadata.
        from pypdf.generic import NameObject, NumberObject
        writer._pages.get_object()[NameObject('/Count')] = NumberObject(1)
        with path.open('wb') as out:
            writer.write(out)
        with patch.object(pdfplumber.pdf.PDF, 'pages', new_callable=PropertyMock,
                          side_effect=AssertionError('must not materialise pages')):
            with self.assertRaisesRegex(LegalReviewRequired, 'page limit'):
                _extract_snapshot(path.read_bytes(), path.name, 1000, False)
        with self.assertRaisesRegex(LegalReviewRequired, 'page limit'):
            parse_pdf(str(path))

    def test_page_count_boundary(self):
        path = self.path('boundary.pdf')
        writer = PdfWriter()
        for _ in range(MAX_PAGES):
            writer.add_blank_page(20, 20)
        with path.open('wb') as out:
            writer.write(out)
        self.assertEqual(len(parse_pdf(str(path)).pages), MAX_PAGES)

    def test_dense_glyphs_refused_before_word_or_table_extraction(self):
        path = self.path('dense.pdf')
        c = canvas.Canvas(str(path))
        c.drawString(10, 100, 'A' * (MAX_PAGE_GLYPHS + 1))
        c.save()
        with patch.object(pdfplumber.page.Page, 'extract_words',
                          side_effect=AssertionError('dense page reached word extraction')):
            with self.assertRaisesRegex(LegalReviewRequired, 'glyph limit'):
                _extract_snapshot(path.read_bytes(), path.name, 2_000_000, False)
            with self.assertRaisesRegex(LegalReviewRequired, 'text exceeds'):
                _extract_snapshot(path.read_bytes(), path.name, 100, False)
        with self.assertRaisesRegex(LegalReviewRequired, 'glyph limit'):
            parse_pdf(str(path))

    def test_heading_and_table_text_counted_in_budget(self):
        path = self.path('budget.pdf')
        c = canvas.Canvas(str(path), pagesize=(400, 400))
        c.drawString(30, 360, 'LEASE')
        c.grid([30, 190, 370], [300, 270, 240])
        c.drawString(35, 280, 'ALPHA')
        c.drawString(195, 280, 'GBP 100')
        c.save()
        doc = parse_pdf(str(path))
        elements = doc.pages[0].elements
        words = sum(len(e.text) for e in elements if e.kind == 'text')
        headings = sum(len(e.text) for e in elements if e.kind == 'heading')
        cells = sum(len(cell or '') for e in elements for row in e.rows for cell in row)
        self.assertGreater(headings, 0)
        self.assertGreater(cells, 0)
        for cap in (words, words + headings, words + headings + cells - 1):
            with self.assertRaisesRegex(LegalReviewRequired, 'text exceeds'):
                parse_pdf(str(path), max_chars=cap)
        self.assertEqual(parse_pdf(str(path), max_chars=words + headings + cells).to_dict(), doc.to_dict())

    def test_multi_page_budget_is_cumulative(self):
        path = self.path('two.pdf')
        c = canvas.Canvas(str(path))
        for _ in range(2):
            c.drawString(30, 100, 'word')
            c.showPage()
        c.save()
        with self.assertRaisesRegex(LegalReviewRequired, 'text exceeds'):
            parse_pdf(str(path), max_chars=7)
        self.assertEqual(len(parse_pdf(str(path), max_chars=8).pages), 2)

    def test_worker_uses_captured_bytes_not_reopened_path(self):
        path = self.path('revision.pdf')
        c = canvas.Canvas(str(path)); c.drawString(30, 100, 'Original'); c.save()
        captured = path.read_bytes()
        def stable_then_replaced(p):
            data = _snapshot(p)
            c = canvas.Canvas(str(p)); c.drawString(30, 100, 'Replacement'); c.save()
            return data
        with patch('conveyancing_skill.pdfplumber_adapter._snapshot', stable_then_replaced):
            doc = parse_pdf(str(path))
        self.assertEqual(doc.sha256, hashlib.sha256(captured).hexdigest())
        self.assertNotEqual(doc.sha256, hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertIn('Original', [e.text for e in doc.pages[0].elements])
        self.assertNotIn('Replacement', [e.text for e in doc.pages[0].elements])

    def test_worker_timeout_returns_controlled_refusal(self):
        path = self.path('small.pdf')
        c = canvas.Canvas(str(path)); c.drawString(30, 100, 'word'); c.save()
        with patch('conveyancing_skill.pdfplumber_adapter.WORKER_TIMEOUT_SECONDS', 0.001):
            with self.assertRaisesRegex(LegalReviewRequired, 'time limit'):
                parse_pdf(str(path))

    def test_graphic_density_refused_before_table_finder(self):
        path = self.path('graphics.pdf')
        c = canvas.Canvas(str(path))
        for i in range(2100):
            c.line(10, i % 500, 50, i % 500)
        c.save()
        with self.assertRaisesRegex(LegalReviewRequired, 'graphics limit'):
            parse_pdf(str(path))


class StructuredSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'source.pdf'
        self.path.write_bytes(b'fictional bytes')

    def test_missing_optional_dependency_is_controlled(self):
        with patch.dict(sys.modules, {'pdfplumber': None}):
            with self.assertRaisesRegex(LegalReviewRequired, 'optional structured-pdf extra'):
                parse_pdf(str(self.path))
            with self.assertRaisesRegex(LegalReviewRequired, 'optional structured-pdf extra'):
                _extract_snapshot(b'fictional bytes', 'source.pdf', 100, False)

    def test_source_snapshot_hash_and_oversize(self):
        self.assertEqual(_snapshot(self.path), b'fictional bytes')
        with self.path.open('wb') as out:
            out.truncate(MAX_FILE_BYTES + 1)
        with self.assertRaisesRegex(LegalReviewRequired, '40 MB'):
            _snapshot(self.path)

    def test_in_place_rewrite_and_atomic_replace_during_read(self):
        original_fdopen = os.fdopen
        old = b'fictional bytes'
        new = b'modified! bytes'
        self.assertEqual(len(old), len(new))
        for mode in ('rewrite', 'replace', 'grow'):
            with self.subTest(mode=mode):
                self.path.write_bytes(old)
                path = self.path
                class InterleavedReader:
                    def __init__(self, fd, flags):
                        self.real = original_fdopen(fd, flags, buffering=0)
                    def __enter__(self):
                        return self
                    def __exit__(self, *exc):
                        self.real.close()
                    def fileno(self):
                        return self.real.fileno()
                    def read(self, cap):
                        first = self.real.read(4)
                        if mode == 'replace':
                            replacement = path.with_name('replacement.pdf')
                            replacement.write_bytes(new)
                            replacement.replace(path)
                        else:
                            with path.open('r+b') as out:
                                out.write(new if mode == 'rewrite' else new * 2)
                        return first + self.real.read(cap - len(first))
                with patch('conveyancing_skill.pdfplumber_adapter.os.fdopen', InterleavedReader):
                    with self.assertRaisesRegex(LegalReviewRequired, 'changed during snapshot'):
                        _snapshot(path)

    def test_malformed_tables_refused(self):
        table = Box(0, 0, 20, 20)
        boxes = [[Box(0, 0, 10, 10), Box(10, 0, 20, 10)]]
        for rows, cells in [
            ([['ALPHA GBP 100']], boxes),
            ([['ALPHA', 'GBP 100']], [[boxes[0][0], None]]),
            ([['ALPHA', 'GBP 100']], [[Box(0, 0, 15, 10), Box(10, 0, 20, 10)]]),
            ([['ALPHA', 'GBP 100']], [[Box(0, 0, 10, 10), Box(10, 0, 30, 10)]]),
            ([['A', 'B'], ['C', 'D']], [boxes[0], [Box(1, 10, 10, 20), Box(10, 10, 20, 20)]]),
            ([['A', 'B'], ['C', 'D']], [boxes[0], [Box(0, 5, 10, 15), Box(10, 5, 20, 15)]]),
        ]:
            with self.subTest(rows=rows, cells=cells), self.assertRaisesRegex(LegalReviewRequired, 'Malformed'):
                _validate_table(rows, cells, table)
        # Sparse geometry can cause a very large rectangular grid.
        too_sparse = SimpleNamespace(cells=[(i, i, i+1, i+1) for i in range(50)])
        with self.assertRaisesRegex(LegalReviewRequired, 'cell limit'):
            _table_geometry(too_sparse)
