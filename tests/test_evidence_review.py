import unittest
from conveyancing_skill.evidence_review import review_claims


class EvidenceReviewTests(unittest.TestCase):
    def test_location_is_checked_and_conflicts_are_preserved(self):
        docs = {'D': {'document_id': 'hash', 'elements': [{'location': 'page 1, block 1', 'text': 'Price 100'}]}}
        claims = [dict(field='price', value=100, document_id='D', location='page 1, block 1', quotation='Price 100'),
                  dict(field='price', value=200, document_id='D', location='page 999', quotation='Price 100')]
        result = review_claims(claims, docs)
        self.assertTrue(result['claims'][0]['quotation_at_location'])
        self.assertFalse(result['claims'][1]['quotation_at_location'])
        self.assertEqual(result['claims'][0]['status'], 'unverified')
        self.assertEqual(result['conflicts'][0]['values'], ['100', '200'])

    def test_missing_or_blank_evidence_never_matches(self):
        docs = {'D': {'elements': [{'location': 'page 1', 'text': 'example'}]}}
        for loc, quote in [('page 1', ''), ('', 'example'), ('page 2', 'example')]:
            result = review_claims([dict(field='x', document_id='D', location=loc, quotation=quote)], docs)
            self.assertFalse(result['claims'][0]['quotation_at_location'])
