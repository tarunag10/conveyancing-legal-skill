"""Evidence-led review aids. Matching text never constitutes visual or legal verification."""
from __future__ import annotations


def review_claims(claims, documents):
    """Check exact locations and quotations in extracted documents; preserve conflicts.

    documents maps IDs to extract_document outputs. Claims are observations with
    field, value, document_id, location and quotation. All conclusions remain
    unverified; extraction may be incomplete or OCR may be misleading.
    """
    if not isinstance(claims, list) or not isinstance(documents, dict):
        raise ValueError('claims must be a list and documents a mapping')
    result = []
    values = {}
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError('each claim must be an object')
        field = claim.get('field')
        if not isinstance(field, str) or not field.strip():
            raise ValueError('each claim requires a field')
        doc = documents.get(claim.get('document_id'))
        loc = claim.get('location')
        quote = claim.get('quotation')
        matches = []
        if isinstance(doc, dict) and isinstance(loc, str) and loc.strip() and isinstance(quote, str) and quote.strip():
            matches = [e for e in doc.get('elements', []) if isinstance(e, dict) and e.get('location') == loc and isinstance(e.get('text'), str) and quote in e['text']]
        result.append({'claim': dict(claim), 'quotation_at_location': bool(matches),
                       'document_id': claim.get('document_id'),
                       'document_fingerprint': doc.get('document_id') if isinstance(doc, dict) else None,
                       'status': 'unverified', 'visual_review_required': True})
        if claim.get('value') is not None:
            values.setdefault(field, set()).add(str(claim['value']))
    conflicts = [{'field': field, 'values': sorted(items)} for field, items in values.items() if len(items) > 1]
    return {'claims': result, 'conflicts': conflicts,
            'limitations': ['Exact text matching does not establish authenticity, legal effect, visual review or completeness.']}
