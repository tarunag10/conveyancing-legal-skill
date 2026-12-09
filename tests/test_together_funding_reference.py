"""Offline checks for the role and search gates in the public checklist."""
from pathlib import Path
from unittest import TestCase

CHECKLIST=Path(__file__).resolve().parents[1]/'skills/together-bridging/references/operational-funding-checklist.md'

class TogetherFundingReferenceTests(TestCase):
    def test_borrower_only_role_is_not_report_certifier(self):
        text=CHECKLIST.read_text(encoding='utf-8')
        for control in ('T08','T10','T32'):
            line=next(line for line in text.splitlines() if line.startswith(f'- {control}:'))
            self.assertIn('borrower alone' if control=='T08' else 'borrower-only',line)
        self.assertIn('An instruction to supply evidence does not confer report-signing authority.',text)

    def test_land_charges_search_results_are_not_interchangeable(self):
        line=next(line for line in CHECKLIST.read_text(encoding='utf-8').splitlines() if line.startswith('- T16:'))
        self.assertIn('K17 (no subsisting entries)',line)
        self.assertIn('K18 (entries revealed)',line)
        self.assertIn('sections 3 and 3.7',line)
        self.assertIn('do not treat the search as clear',line)
