"""Opt-in local born-digital PDF evidence extraction; never invokes OCR."""
from __future__ import annotations

import hashlib
import io
import importlib.util
import json
import os
import stat
import subprocess
import sys
from math import isfinite
from pathlib import Path

from .engine import LegalReviewRequired
from .structured_document import Box, Element, Page, StructuredDocument

MAX_FILE_BYTES = 40_000_000
MAX_PAGES = 250
MAX_CHARS = 2_000_000
MAX_PAGE_GLYPHS = 30_000
MAX_PAGE_GRAPHICS = 4_000
MAX_TABLE_EDGES = 400
MAX_TABLE_CELLS = 2_000
MAX_PAGE_TABLE_CELLS = 4_000
MAX_DOCUMENT_SLOTS = 100_000  # elements plus table grid slots (including empty cells)
WORKER_TIMEOUT_SECONDS = 90
WORKER_MEMORY_BYTES = 768 * 1024 * 1024


def _fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _snapshot(path: Path) -> bytes:
    """Read a bounded regular-file snapshot, detecting ordinary concurrent writes/replacements."""
    try:
        expected = path.stat()
        if not stat.S_ISREG(expected.st_mode) or path.suffix.lower() != '.pdf':
            raise LegalReviewRequired('Provide an existing local PDF file')
        # Nonblocking open prevents a replacement FIFO from hanging on POSIX.
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0))
        with os.fdopen(fd, 'rb') as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode) or _fingerprint(before) != _fingerprint(expected):
                raise LegalReviewRequired('PDF source changed during snapshot; retry with a stable copy')
            if before.st_size > MAX_FILE_BYTES:
                raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
            data = source.read(MAX_FILE_BYTES + 1)
            after = os.fstat(source.fileno())
            current = path.stat()
        if len(data) > MAX_FILE_BYTES:
            raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
        if (len(data) != before.st_size or _fingerprint(before) != _fingerprint(after)
                or _fingerprint(before) != _fingerprint(current)):
            raise LegalReviewRequired('PDF source changed during snapshot; retry with a stable copy')
        return data
    except OSError as exc:
        raise LegalReviewRequired('Cannot obtain stable local PDF snapshot; inspect source') from exc


def _box(coords):
    if coords is None:
        return None
    box = Box(*(float(v) for v in coords))
    if not all(isfinite(v) for v in (box.x0, box.top, box.x1, box.bottom)):
        raise LegalReviewRequired('Invalid PDF geometry; inspect original')
    if box.x0 > box.x1 or box.top > box.bottom:
        raise LegalReviewRequired('Invalid PDF geometry; inspect original')
    return box


class _Budget:
    def __init__(self, max_chars):
        self.remaining = max_chars
        self.slots = MAX_DOCUMENT_SLOTS

    def add(self, page, element):
        chars = len(element.text) + sum(len(cell or '') for row in element.rows for cell in row)
        slots = 1 + sum(len(row) for row in element.rows)
        if chars > self.remaining:
            raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
        if slots > self.slots:
            raise LegalReviewRequired('Structured output exceeds safe element/cell limit; split document for review')
        self.remaining -= chars
        self.slots -= slots
        page.elements.append(element)


def _table_geometry(table):
    """Check grid size before extracting cell text; preserve None for merged/absent cells."""
    if len(table.cells) > MAX_TABLE_CELLS:
        raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
    # A sparse grid can expand into rows * columns, even with few physical cells.
    columns = {cell[0] for cell in table.cells}
    rows = {cell[1] for cell in table.cells}
    if len(columns) * len(rows) > MAX_TABLE_CELLS:
        raise LegalReviewRequired('PDF table exceeds safe cell limit; inspect original')
    boxes = [[_box(cell) for cell in row.cells] for row in table.rows]
    if not boxes or not boxes[0] or any(len(row) != len(boxes[0]) for row in boxes):
        raise LegalReviewRequired('Malformed PDF table geometry; inspect original')
    return boxes


def _validate_table(rows, boxes, table_box):
    if len(rows) != len(boxes) or any(len(row) != len(cells) for row, cells in zip(rows, boxes)):
        raise LegalReviewRequired('Malformed PDF table row/column alignment; inspect original')
    previous_top = None
    column_starts = {}
    prior_cells = []
    for row, cells in zip(rows, boxes):
        previous_right = None
        row_top = None
        for index, (text, cell) in enumerate(zip(row, cells)):
            if cell is None:
                if text is not None:
                    raise LegalReviewRequired('Malformed PDF table missing cell geometry; inspect original')
                continue
            if (not isinstance(text, str) or not cell.x0 < cell.x1 or not cell.top < cell.bottom
                    or not (table_box.x0 <= cell.x0 < cell.x1 <= table_box.x1
                            and table_box.top <= cell.top < cell.bottom <= table_box.bottom)
                    or (previous_right is not None and cell.x0 < previous_right)
                    or (row_top is not None and cell.top != row_top)):
                raise LegalReviewRequired('Malformed PDF table cell geometry; inspect original')
            if index in column_starts and cell.x0 != column_starts[index]:
                raise LegalReviewRequired('Malformed PDF table column alignment; inspect original')
            column_starts[index] = cell.x0
            if any(cell.x0 < old.x1 and old.x0 < cell.x1
                   and cell.top < old.bottom and old.top < cell.bottom for old in prior_cells):
                raise LegalReviewRequired('Malformed PDF table overlapping cells; inspect original')
            prior_cells.append(cell)
            previous_right = cell.x1
            row_top = cell.top
        if row_top is None or (previous_top is not None and row_top <= previous_top):
            raise LegalReviewRequired('Malformed PDF table row order; inspect original')
        previous_top = row_top


def _table_candidate(source, table, words, boxes, borderless, remaining):
    from pdfplumber.utils import extract_text

    table_box = _box(table.bbox)
    # Extract one cell at a time instead of materialising all table text first.
    # Match pdfplumber's midpoint assignment; count corrected borderless cells.
    rows = []
    for cells in boxes:
        row = []
        for cell in cells:
            if cell is None:
                row.append(None)
                continue
            if borderless and cell is cells[-1]:
                overlaps = [w for w in words if cell.x0 <= w['x0'] <= cell.x1
                            and cell.top <= (w['top'] + w['bottom']) / 2 < cell.bottom]
                if overlaps:
                    cell.x1 = max(cell.x1, max(w['x1'] for w in overlaps))
                    table_box.x1 = max(table_box.x1, cell.x1)
            chars = [char for char in source.chars
                     if cell.x0 <= (char['x0'] + char['x1']) / 2 < cell.x1
                     and cell.top <= (char['top'] + char['bottom']) / 2 < cell.bottom]
            text = extract_text(chars) if chars else ''
            remaining -= len(text)
            if remaining < 0:
                raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
            row.append(text)
        rows.append(row)
    _validate_table(rows, boxes, table_box)
    return Element('table', bbox=table_box, rows=rows, cell_boxes=boxes,
                   detection='borderless_candidate' if borderless else 'ruled_candidate')


def _extract_snapshot(data, file_name, max_chars, borderless_tables):
    """Worker entry point. Explicit limits apply before layout and table expansion."""
    try:
        import pdfplumber
        from pdfminer.pdfpage import PDFPage
        from pdfminer.pdfinterp import PDFPageInterpreter
        from pdfplumber.page import PDFPageAggregatorWithMarkedContent, Page as ProviderPage
        from pdfplumber.table import TableFinder
    except ImportError as exc:
        raise LegalReviewRequired('Install the optional structured-pdf extra') from exc

    class BoundedAggregator(PDFPageAggregatorWithMarkedContent):
        glyphs = 0
        visible_chars = 0
        graphics = 0

        def render_char(self, *args, **kwargs):
            self.glyphs += 1
            if self.glyphs > MAX_PAGE_GLYPHS:
                raise LegalReviewRequired('Dense PDF page exceeds safe glyph limit; inspect original')
            result = super().render_char(*args, **kwargs)
            # Count decoded text, including multi-character glyphs, before layout grouping.
            self.visible_chars += sum(not c.isspace() for c in self.cur_item._objs[-1].get_text())
            if self.visible_chars > budget.remaining:
                raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
            return result

        def charge_graphics(self, count=1):
            self.graphics += count
            if self.graphics > MAX_PAGE_GRAPHICS:
                raise LegalReviewRequired('Dense PDF page exceeds safe graphics limit; inspect original')

        def paint_path(self, gstate, stroke, fill, evenodd, path):
            self.charge_graphics(len(path))
            return super().paint_path(gstate, stroke, fill, evenodd, path)

        def render_image(self, *args, **kwargs):
            self.charge_graphics()
            return super().render_image(*args, **kwargs)

        def begin_figure(self, *args, **kwargs):
            self.charge_graphics()
            return super().begin_figure(*args, **kwargs)

    class BoundedTableFinder(TableFinder):
        def get_edges(self):
            edges = super().get_edges()
            if len(edges) > MAX_TABLE_EDGES:
                raise LegalReviewRequired('PDF table exceeds safe edge limit; inspect original')
            return edges

    pages = []
    budget = _Budget(max_chars)
    with io.BytesIO(data) as stream:
        pdf = pdfplumber.open(stream)
        try:
            if pdf.doc.encryption is not None:
                raise LegalReviewRequired('Encrypted PDF: obtain authorised decrypted copy')
            # Do not trust the PDF's declared /Count, or access pdf.pages (eager).
            page_objects = []
            for obj in PDFPage.create_pages(pdf.doc):
                if len(page_objects) == MAX_PAGES:
                    raise LegalReviewRequired(f'PDF exceeds safe page limit ({MAX_PAGES}); split document for review')
                page_objects.append(obj)
            if not page_objects:
                raise LegalReviewRequired('PDF has no readable pages; inspect original')
            doctop = 0
            for number, obj in enumerate(page_objects, 1):
                source = ProviderPage(pdf, obj, page_number=number, initial_doctop=doctop)
                try:
                    page = Page(number, float(source.width), float(source.height), rotation=source.rotation or 0)
                    if not all(isfinite(v) and v > 0 for v in (page.width, page.height)):
                        raise LegalReviewRequired('Invalid PDF page dimensions; inspect original')
                    doctop += source.height
                    page.warnings.append('Text is in approximate geometric order, not verified reading order; inspect columns, headings, tables, plans, forms and annotations against the original.')
                    device = BoundedAggregator(pdf.rsrcmgr, pageno=number, laparams=pdf.laparams)
                    PDFPageInterpreter(pdf.rsrcmgr, device).process_page(obj)
                    source._layout = device.get_result()
                    words = source.extract_words(use_text_flow=False)
                    for word in words:
                        budget.add(page, Element('text', word['text'], _box((word['x0'], word['top'], word['x1'], word['bottom']))))
                    for line in source.extract_text_lines():
                        text = line['text'].strip()
                        if 3 <= len(text) <= 100 and any(c.isalpha() for c in text) and text.isupper():
                            budget.add(page, Element('heading', text, _box((line['x0'], line['top'], line['x1'], line['bottom'])), detection='uppercase_heuristic'))
                    if len(source.edges) > MAX_TABLE_EDGES:
                        raise LegalReviewRequired('PDF page exceeds safe table edge limit; inspect original')
                    page_cells = 0
                    for borderless in ([False, True] if borderless_tables else [False]):
                        if borderless:
                            page.warnings.append('Borderless table detection enabled: candidates may omit, split, duplicate or invent rows and columns; review against the original.')
                        settings = {'vertical_strategy': 'text', 'horizontal_strategy': 'text'} if borderless else None
                        for table in BoundedTableFinder(source, settings).tables:
                            boxes = _table_geometry(table)
                            page_cells += sum(len(row) for row in boxes)
                            if page_cells > MAX_PAGE_TABLE_CELLS or sum(len(row) for row in boxes) + 1 > budget.slots:
                                raise LegalReviewRequired('PDF page exceeds safe table cell limit; inspect original')
                            budget.add(page, _table_candidate(source, table, words, boxes, borderless, budget.remaining))
                    if not words:
                        page.ocr_may_be_required = True
                        page.warnings.append('No extractable text; inspect visually and consider separately authorised OCR. Do not assume a blank page.')
                    if source.images:
                        page.ocr_may_be_required = True
                        page.warnings.append('Images present: page may contain additional scanned evidence even where text is extractable. Inspect visually; separately authorise OCR.')
                    if source.cropbox != source.mediabox:
                        page.warnings.append('Crop box differs from media box; content outside the visible crop may be included. Verify coordinates and text against the original.')
                    if source.rotation:
                        page.warnings.append('Page is rotated; verify coordinates and text orientation against the original.')
                    pages.append(page)
                finally:
                    source.close()
        finally:
            # PDF.close() accesses pdf.pages and would eagerly enumerate even on refusal.
            pdf.flush_cache()
    return StructuredDocument(file_name, hashlib.sha256(data).hexdigest(), 'pdfplumber', pdfplumber.__version__, pages,
        ['Table and heading entries overlap word entries; tables are candidates, not verified facts. No OCR was performed.'])


def _from_dict(result):
    for page in result['pages']:
        for element in page['elements']:
            if element['bbox'] is not None:
                element['bbox'] = Box(**element['bbox'])
            element['cell_boxes'] = [[Box(**cell) if cell is not None else None for cell in row]
                                     for row in element['cell_boxes']]
        page['elements'] = [Element(**element) for element in page['elements']]
    result['pages'] = [Page(**page) for page in result['pages']]
    return StructuredDocument(**result)


def parse_pdf(path: str, *, max_chars: int = MAX_CHARS, borderless_tables: bool = False) -> StructuredDocument:
    if type(max_chars) is not int or not 1 <= max_chars <= MAX_CHARS or type(borderless_tables) is not bool:
        raise LegalReviewRequired('Invalid extraction options')
    p = Path(path)
    data = _snapshot(p)
    try:
        if importlib.util.find_spec('pdfplumber') is None:
            raise LegalReviewRequired('Install the optional structured-pdf extra')
    except (ImportError, ValueError) as exc:
        raise LegalReviewRequired('Install the optional structured-pdf extra') from exc
    # Separate process bounds wall time and isolates provider caches. No temp files or network.
    env = os.environ.copy()
    package_root = str(Path(__file__).resolve().parent.parent)
    env['PYTHONPATH'] = os.pathsep.join(filter(None, (package_root, env.get('PYTHONPATH'))))
    try:
        completed = subprocess.run(
            [sys.executable, '-m', 'conveyancing_skill._pdf_worker', str(max_chars), str(int(borderless_tables))],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=WORKER_TIMEOUT_SECONDS, check=False, env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise LegalReviewRequired('PDF extraction exceeded time limit; inspect original') from exc
    except OSError as exc:
        raise LegalReviewRequired('Cannot start local PDF extraction worker; inspect original') from exc
    if completed.returncode:
        raise LegalReviewRequired('PDF extraction worker failed or exceeded resource limits; inspect original')
    try:
        result = json.loads(completed.stdout)
        if not isinstance(result, dict):
            raise ValueError('invalid worker envelope')
        if 'error' in result:
            raise LegalReviewRequired(str(result['error']))
        document = _from_dict(result)
    except LegalReviewRequired:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise LegalReviewRequired('Invalid PDF worker output; inspect original') from exc
    if document.sha256 != hashlib.sha256(data).hexdigest():
        raise LegalReviewRequired('PDF snapshot hash mismatch; inspect original')
    document.file_name = p.name
    return document
