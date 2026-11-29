"""Regression coverage for the 23 November 2026 TR1 panel 6 clarification."""
import json
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from conveyancing_skill.form_validation import validate_tr1_panel6
from conveyancing_skill.cli import main


ROOT = Path(__file__).resolve().parents[1]


class TR1Panel6ValidationTests(unittest.TestCase):
    def test_care_of_postal_address_is_accepted(self):
        self.assertEqual([], validate_tr1_panel6([
            {"type": "postal", "value": "c/o Example Person, 1 High Street, London, N1 1AA", "care_of": True}
        ]))

    def test_permitted_three_address_combinations_are_accepted(self):
        examples = [
            [{"type": "postal", "value": "1 High Street"}, {"type": "postal", "value": "2 High Street"}, {"type": "postal", "value": "3 High Street"}],
            [{"type": "postal", "value": "1 High Street"}, {"type": "email", "value": "person@example.test"}, {"type": "email", "value": "other@example.test"}],
            [{"type": "postal", "value": "1 High Street"}, {"type": "uk_dx", "value": "DX 12345, London", "uk_dx_confirmed": True}, {"type": "email", "value": "person@example.test"}],
            [{"type": "postal", "value": "1 High Street", "country": "US"}, {"type": "uk_dx", "value": "DX 12345, London", "uk_dx_confirmed": True}],
        ]
        for addresses in examples:
            with self.subTest(addresses=addresses):
                self.assertEqual([], validate_tr1_panel6(addresses))

    def test_more_than_three_addresses_is_rejected(self):
        addresses = [{"type": "postal", "value": "1 High Street"}] * 4
        self.assertTrue(any("no more than three" in x for x in validate_tr1_panel6(addresses)))

    def test_postal_address_is_required(self):
        errors = validate_tr1_panel6([
            {"type": "email", "value": "person@example.test"},
            {"type": "uk_dx", "value": "DX 12345, London", "uk_dx_confirmed": True},
        ])
        self.assertTrue(any("must be postal" in x for x in errors))

    def test_unconfirmed_uk_dx_is_rejected(self):
        errors = validate_tr1_panel6([
            {"type": "postal", "value": "1 High Street"},
            {"type": "uk_dx", "value": "DX 12345, London"},
        ])
        self.assertTrue(any("confirm that this is a UK DX" in x for x in errors))

    def test_malformed_address_type_is_reported_not_crashed(self):
        errors = validate_tr1_panel6([
            {"type": ["postal"], "value": "1 High Street"}
        ])
        self.assertTrue(any("type must be postal" in x for x in errors))

    def test_each_transferee_is_validated_separately(self):
        transferees = [
            [{"type": "postal", "value": "1 High Street", "care_of": True}],
            [{"type": "email", "value": "second@example.test"}],
        ]
        results = [validate_tr1_panel6(addresses) for addresses in transferees]
        self.assertEqual([], results[0])
        self.assertTrue(any("must be postal" in x for x in results[1]))

    def test_rule_record_captures_transitional_position_and_sources(self):
        record = json.loads((ROOT / "knowledge/forms/TR1_PANEL6_VALIDATION.json").read_text())
        rules = record["rules"]
        self.assertTrue(rules["care_of_address_permitted_as_postal"])
        self.assertFalse(rules["transitional_rule_identified"])
        self.assertEqual(3, rules["maximum_addresses_per_transferee"])

    def test_cli_returns_failure_for_missing_postal_address(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "panel6.json"
            path.write_text(json.dumps({"addresses": [{"type": "email", "value": "person@example.test"}]}))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["validate-tr1-panel6", str(path)])
        self.assertEqual(1, code)
        self.assertIn('"status": "FAIL"', output.getvalue())
