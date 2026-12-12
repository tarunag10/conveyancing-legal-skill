"""Fictional layout checks: text presence is not legal correctness."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from conveyancing_skill.engine import LegalReviewRequired
from conveyancing_skill.extract import extract_document
from conveyancing_skill.pdfplumber_adapter import parse_pdf

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from PIL import Image, ImageDraw
    from pypdf import PdfReader, PdfWriter
    import pdfplumber
except ImportError:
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
        joined = ' '.join(cell or '' for t in tables for row in t.rows for cell in row)
        for value in ('ALPHA', 'BETA', '99 YEARS', 'GBP 200'): self.assertIn(value, joined)
        self.assertTrue(any(b is not None for row in tables[0].cell_boxes for b in row))
        self.assertTrue(any('candidates may' in w for w in page.warnings))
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
