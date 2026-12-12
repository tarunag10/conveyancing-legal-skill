"""Opt-in local born-digital PDF evidence extraction; never invokes OCR."""
from __future__ import annotations
import hashlib
import io
from pathlib import Path
from .engine import LegalReviewRequired
from .structured_document import Box, Element, Page, StructuredDocument


def _box(coords):
    return Box(*(float(v) for v in coords)) if coords is not None else None


def _borderless_candidate(source, table, words):
    """Extend a clipped right edge only across words that begin in the last cell."""
    rows = table.extract()
    boxes = [[_box(cell) for cell in row.cells] for row in table.rows]
    table_box = _box(table.bbox)
    for row_index, cells in enumerate(boxes):
        if not cells or cells[-1] is None:
            continue
        cell = cells[-1]
        overlaps = [w for w in words if cell.x0 <= w['x0'] <= cell.x1
                    and cell.top <= (w['top'] + w['bottom']) / 2 < cell.bottom]
        if overlaps:
            end = max(w['x1'] for w in overlaps)
            if end > cell.x1:
                cell.x1 = end
                table_box.x1 = max(table_box.x1, end)
                rows[row_index][-1] = source.crop((cell.x0, cell.top, cell.x1, cell.bottom)).extract_text() or ''
    return Element('table', bbox=table_box, rows=rows, cell_boxes=boxes, detection='borderless_candidate')


def parse_pdf(path: str, *, max_chars: int = 2_000_000, borderless_tables: bool = False) -> StructuredDocument:
    if type(max_chars) is not int or max_chars < 1 or type(borderless_tables) is not bool:
        raise LegalReviewRequired('Invalid extraction options')
    p = Path(path)
    if not p.is_file() or p.suffix.lower() != '.pdf':
        raise LegalReviewRequired('Provide an existing local PDF file')
    if p.stat().st_size > 40_000_000:
        raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
    data = p.read_bytes()
    if len(data) > 40_000_000:
        raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
    try:
        import pdfplumber
    except ImportError as exc:
        raise LegalReviewRequired('Install the optional structured-pdf extra') from exc
    pages = []
    total = 0
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if pdf.doc.encryption is not None:
                raise LegalReviewRequired('Encrypted PDF: obtain authorised decrypted copy')
            for number, source in enumerate(pdf.pages, 1):
                page = Page(number, float(source.width), float(source.height), rotation=source.rotation or 0)
                page.warnings.append('Text is in approximate geometric order, not verified reading order; inspect columns, headings, tables, plans, forms and annotations against the original.')
                words = source.extract_words(use_text_flow=False)
                for word in words:
                    text = word['text']
                    total += len(text)
                    page.elements.append(Element('text', text, _box((word['x0'], word['top'], word['x1'], word['bottom']))))
                for line in source.extract_text_lines():
                    text = line['text'].strip()
                    if 3 <= len(text) <= 100 and any(c.isalpha() for c in text) and text.isupper():
                        page.elements.append(Element('heading', text, _box((line['x0'], line['top'], line['x1'], line['bottom'])), detection='uppercase_heuristic'))
                for table in source.find_tables():
                    page.elements.append(Element('table', bbox=_box(table.bbox), rows=table.extract(),
                        cell_boxes=[[_box(cell) for cell in row.cells] for row in table.rows], detection='ruled_candidate'))
                if borderless_tables:
                    page.warnings.append('Borderless table detection enabled: candidates may omit, split, duplicate or invent rows and columns; review against the original.')
                    for table in source.find_tables(table_settings={'vertical_strategy': 'text', 'horizontal_strategy': 'text'}):
                        page.elements.append(_borderless_candidate(source, table, words))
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
                if total > max_chars:
                    raise LegalReviewRequired('Extracted text exceeds safe size; split document for review')
                pages.append(page)
                source.close()
    except LegalReviewRequired:
        raise
    except Exception as exc:
        raise LegalReviewRequired(f'PDF structured extraction failed; inspect original: {exc}') from exc
    return StructuredDocument(p.name, hashlib.sha256(data).hexdigest(), 'pdfplumber', pdfplumber.__version__, pages,
        ['Table and heading entries overlap word entries; tables are candidates, not verified facts. No OCR was performed.'])
